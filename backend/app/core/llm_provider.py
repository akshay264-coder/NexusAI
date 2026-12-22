import asyncio
import json
import time
from typing import Any, AsyncGenerator, Awaitable, Callable, Dict, Optional
import httpx
from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.core.llm_runtime import (
    CLOUD_PROVIDER_METADATA,
    get_cloud_api_key,
    get_runtime_llm_config,
    is_cloud_key_configured,
    probe_ollama,
    resolve_effective_provider_and_model,
)

# Transparent reference pricing ($ USD per 1K tokens blended/input-output estimate)
MODEL_PRICING_PER_1K_TOKENS: Dict[str, float] = {
    "gpt-4o-mini": 0.0004,
    "gpt-4o": 0.005,
    "gpt-4.1-mini": 0.0008,
    "claude-3-5-sonnet-latest": 0.006,
    "claude-3-haiku-20240307": 0.0006,
    "gemini-2.0-flash": 0.0003,
    "gemini-2.0-flash-lite": 0.00015,
    "gemini-1.5-pro": 0.0035,
    "llama-3.1-8b-instant": 0.00008,
    "llama-3.3-70b-versatile": 0.0007,
    "mixtral-8x7b-32768": 0.00024,
}


class LLMProviderError(RuntimeError):
    """Raised when an external LLM provider fails and demo fallback is disabled."""


class LLMResponse(BaseModel):
    content: str
    provider: str
    model: str
    tokens_used: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    latency_ms: float = 0.0
    is_demo_mode: bool = True


def estimate_cost_usd(model: str, tokens_used: Optional[int]) -> Optional[float]:
    if tokens_used is None or tokens_used <= 0:
        return None
    rate = MODEL_PRICING_PER_1K_TOKENS.get(model)
    if rate is None:
        return None
    return round((tokens_used / 1000.0) * rate, 6)


class LLMProvider:
    """Unified provider router supporting Demo, local Ollama, and Cloud (Gemini, OpenAI, Groq, Anthropic)."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        allow_fallback: Optional[bool] = None,
    ):
        state = get_runtime_llm_config()
        if provider is None:
            _, eff_provider, eff_model = resolve_effective_provider_and_model()
            self.provider = eff_provider
            self.model = model or eff_model
        else:
            norm = provider.strip().lower()
            if norm == "cloud":
                self.provider = state["cloud_provider"]
                self.model = model or state["cloud_model"]
            elif norm == "ollama":
                self.provider = "ollama"
                self.model = model or state["ollama_model"]
            else:
                self.provider = norm
                if model:
                    self.model = model
                elif norm in CLOUD_PROVIDER_METADATA:
                    self.model = CLOUD_PROVIDER_METADATA[norm]["default_model"]
                else:
                    self.model = "nexus-deterministic-demo-v1"

        self.demo_mode = self.provider == "demo"
        self.allow_fallback = (
            settings.ALLOW_LIVE_FALLBACK_TO_DEMO
            if allow_fallback is None
            else allow_fallback
        )

    def _effective_ollama_model(self) -> str:
        if self.model and self.model != "nexus-deterministic-demo-v1":
            return self.model
        return get_runtime_llm_config()["ollama_model"]

    def _effective_cloud_model(self, provider: str) -> str:
        if self.model and self.model != "nexus-deterministic-demo-v1":
            return self.model
        return CLOUD_PROVIDER_METADATA[provider]["default_model"]

    def check_health(self) -> Dict[str, Any]:
        """Distinguish demo mode, configured credentials, and live reachability."""
        if self.demo_mode or self.provider == "demo":
            return {
                "provider": "demo",
                "configured": True,
                "reachable": True,
                "status": "healthy",
                "details": "Deterministic demo provider active (live API calls disabled).",
            }

        if self.provider in CLOUD_PROVIDER_METADATA:
            meta = CLOUD_PROVIDER_METADATA[self.provider]
            if not is_cloud_key_configured(self.provider):
                return {
                    "provider": self.provider,
                    "configured": False,
                    "reachable": False,
                    "status": "unconfigured",
                    "details": f"{meta['env_var']} is not configured.",
                }
            return {
                "provider": self.provider,
                "configured": True,
                "reachable": None,
                "status": "configured",
                "details": f"{meta['label']} key configured (opt-in live verification required).",
            }

        if self.provider == "ollama":
            probe = probe_ollama(get_runtime_llm_config()["ollama_base_url"], timeout=1.5)
            return {
                "provider": "ollama",
                "configured": True,
                "reachable": probe["reachable"],
                "status": "healthy" if probe["reachable"] else "degraded",
                "models": probe["models"],
                "details": (
                    "Local Ollama daemon reachable."
                    if probe["reachable"]
                    else "Ollama daemon unreachable at configured OLLAMA_BASE_URL."
                ),
            }

        return {
            "provider": self.provider,
            "configured": False,
            "reachable": False,
            "status": "unconfigured",
            "details": f"Unsupported provider '{self.provider}'.",
        }

    def generate(
        self,
        prompt: str,
        system_instruction: str = "You are a specialized enterprise risk intelligence agent.",
        context_data: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        if self.demo_mode or self.provider == "demo":
            return self._generate_demo_response(prompt, system_instruction, context_data)

        last_err: Optional[Exception] = None
        for attempt in range(settings.LLM_MAX_RETRIES + 1):
            try:
                if self.provider == "ollama":
                    return self._generate_ollama_response(prompt, system_instruction)
                if self.provider == "openai":
                    return self._generate_openai_compat_response(
                        "openai",
                        "https://api.openai.com/v1/chat/completions",
                        prompt,
                        system_instruction,
                    )
                if self.provider == "groq":
                    return self._generate_openai_compat_response(
                        "groq",
                        "https://api.groq.com/openai/v1/chat/completions",
                        prompt,
                        system_instruction,
                    )
                if self.provider == "gemini":
                    return self._generate_gemini_response(prompt, system_instruction)
                if self.provider == "anthropic":
                    return self._generate_anthropic_response(prompt, system_instruction)
                raise LLMProviderError(f"Unsupported LLM provider '{self.provider}'.")
            except Exception as exc:
                last_err = exc
                if attempt < settings.LLM_MAX_RETRIES and not isinstance(exc, LLMProviderError):
                    time.sleep(min(2.0, 0.25 * (2**attempt)))
                elif isinstance(exc, LLMProviderError) and "missing" in str(exc).lower():
                    break

        if self.allow_fallback:
            return self._generate_demo_response(prompt, system_instruction, context_data)
        raise LLMProviderError(f"External provider '{self.provider}' failed after retries: {last_err}")

    def _build_demo_narrative(self, prompt: str, context_data: Optional[Dict[str, Any]] = None) -> str:
        ctx = context_data or {}
        citations = ctx.get("citations") or []
        if ctx.get("enterprise_summary"):
            cite_block = ""
            if citations:
                c1 = "[1]" if len(citations) >= 1 else ""
                c2 = "[2]" if len(citations) >= 2 else c1
                c3 = "[3]" if len(citations) >= 3 else c1
                cite_lines = "\n".join(
                    f"[{c['index']}] {c['source_name']} ({c['page_or_row']}) — {c['excerpt'][:110]}"
                    for c in citations[:4]
                )
                cite_block = f"\n\nSupporting Evidence Markers:\n{cite_lines}"
                return (
                    f"[DEMO MODE: Deterministic Grounded Synthesis]\n\n"
                    f"Query: {prompt.strip()}\n\n"
                    f"{ctx['enterprise_summary']} {c1}\n\n"
                    f"Recommended Immediate Actions:\n"
                    f"1. Dual-source single-source Tier-1 components (highest concentration: Pacific Silicon Foundry, SUP-001) {c1}.\n"
                    f"2. Expand safety stock buffers beyond 30 days on critical lead-time bottlenecks to prevent revenue exposure {c2}.\n"
                    f"3. Maintain standby revolving liquidity protection to preserve covenant headroom under 45-day disruption stress {c3}."
                    f"{cite_block}"
                )
            return (
                f"[DEMO MODE: Deterministic Grounded Synthesis]\n\n"
                f"Query: {prompt.strip()}\n\n"
                f"{ctx['enterprise_summary']}\n\n"
                f"Recommended Immediate Actions:\n"
                f"1. Dual-source single-source Tier-1 components (highest concentration: Pacific Silicon Foundry, SUP-001).\n"
                f"2. Expand safety stock buffers beyond 30 days on critical lead-time bottlenecks to prevent revenue exposure.\n"
                f"3. Maintain standby revolving liquidity protection to preserve covenant headroom under 45-day disruption stress."
            )
        agent_role = ctx.get("agent_role", "Intelligence Analyst")
        return (
            f"[DEMO MODE: Deterministic Grounded Synthesis]\n"
            f"Agent Role: {agent_role}\n"
            f"Synthesized evidence from deterministic calculations and knowledge graph topology."
        )

    def _generate_demo_response(
        self,
        prompt: str,
        system_instruction: str,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        return LLMResponse(
            content=self._build_demo_narrative(prompt, context_data),
            provider="demo-deterministic",
            model="deterministic-rule-engine-v1",
            tokens_used=None,
            estimated_cost_usd=None,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=True,
        )

    def _generate_ollama_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        t0 = time.perf_counter()
        base_url = get_runtime_llm_config()["ollama_base_url"]
        target_model = self._effective_ollama_model()
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS, trust_env=False) as client:
            res = client.post(
                f"{base_url}/api/generate",
                json={
                    "model": target_model,
                    "prompt": f"System: {system_instruction}\nUser: {prompt}",
                    "stream": False,
                },
            )
        res.raise_for_status()
        data = res.json()
        return LLMResponse(
            content=data.get("response", ""),
            provider="ollama",
            model=target_model,
            tokens_used=data.get("eval_count"),
            estimated_cost_usd=0.0,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    def _generate_openai_compat_response(
        self,
        provider_name: str,
        endpoint_url: str,
        prompt: str,
        system_instruction: str,
    ) -> LLMResponse:
        api_key = get_cloud_api_key(provider_name)
        meta = CLOUD_PROVIDER_METADATA[provider_name]
        if not api_key:
            raise LLMProviderError(f"{meta['env_var']} is missing.")

        t0 = time.perf_counter()
        target_model = self._effective_cloud_model(provider_name)
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS, trust_env=False) as client:
            res = client.post(
                endpoint_url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": target_model,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
        if res.status_code == 429:
            raise LLMProviderError(f"{meta['label']} rate limit (429) exceeded.")
        res.raise_for_status()
        data = res.json()
        content = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens")
        return LLMResponse(
            content=content,
            provider=provider_name,
            model=target_model,
            tokens_used=tokens,
            estimated_cost_usd=estimate_cost_usd(target_model, tokens),
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    def _generate_gemini_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        api_key = get_cloud_api_key("gemini")
        if not api_key:
            raise LLMProviderError("GEMINI_API_KEY is missing.")

        t0 = time.perf_counter()
        target_model = self._effective_cloud_model("gemini")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent"
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS, trust_env=False) as client:
            res = client.post(
                url,
                params={"key": api_key},
                json={
                    "system_instruction": {"parts": [{"text": system_instruction}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                },
            )
        if res.status_code == 429:
            raise LLMProviderError("Google Gemini rate limit (429) exceeded.")
        res.raise_for_status()
        data = res.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        content = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata", {})
        tokens = usage.get("totalTokenCount")
        return LLMResponse(
            content=content,
            provider="gemini",
            model=target_model,
            tokens_used=tokens,
            estimated_cost_usd=estimate_cost_usd(target_model, tokens),
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    def _generate_anthropic_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        api_key = get_cloud_api_key("anthropic")
        if not api_key:
            raise LLMProviderError("ANTHROPIC_API_KEY is missing.")

        t0 = time.perf_counter()
        target_model = self._effective_cloud_model("anthropic")
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS, trust_env=False) as client:
            res = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": target_model,
                    "max_tokens": 1024,
                    "system": system_instruction,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        if res.status_code == 429:
            raise LLMProviderError("Anthropic rate limit (429) exceeded.")
        res.raise_for_status()
        data = res.json()
        content = data["content"][0]["text"]
        usage = data.get("usage", {})
        tokens = (usage.get("input_tokens", 0) or 0) + (usage.get("output_tokens", 0) or 0)
        return LLMResponse(
            content=content,
            provider="anthropic",
            model=target_model,
            tokens_used=tokens or None,
            estimated_cost_usd=estimate_cost_usd(target_model, tokens or None),
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    # ------------------------------------------------------------------
    # Async Token-by-Token SSE Streaming (Demo, Ollama, Gemini, OpenAI, Groq, Anthropic)
    # ------------------------------------------------------------------

    async def stream_generate(
        self,
        prompt: str,
        system_instruction: str = "You are NexusAI, an enterprise financial and supply chain risk intelligence analyst.",
        context_data: Optional[Dict[str, Any]] = None,
        cancel_check: Optional[Callable[[], Awaitable[bool]]] = None,
        demo_delay_seconds: float = 0.025,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        t0 = time.perf_counter()
        eff_mode = "demo" if self.demo_mode or self.provider == "demo" else ("ollama" if self.provider == "ollama" else "cloud")
        eff_model = (
            "deterministic-rule-engine-v1"
            if eff_mode == "demo"
            else (self._effective_ollama_model() if eff_mode == "ollama" else self._effective_cloud_model(self.provider))
        )

        citations = (context_data or {}).get("citations") or []
        run_id = (context_data or {}).get("run_id")

        if eff_mode == "demo":
            meta_payload: Dict[str, Any] = {
                "mode": "demo",
                "provider": "demo-deterministic",
                "model": eff_model,
                "is_demo_mode": True,
                "fallback_used": False,
            }
            if run_id:
                meta_payload["run_id"] = run_id
            if citations:
                meta_payload["citations"] = citations
            yield {"meta": meta_payload}
            if citations:
                yield {"citations": citations}
            text = self._build_demo_narrative(prompt, context_data)
            async for chunk in self._stream_simulated_words(text, cancel_check, demo_delay_seconds):
                yield {"token": chunk}
            if cancel_check and await cancel_check():
                return
            done_payload: Dict[str, Any] = {
                "done": True,
                "provider": "demo-deterministic",
                "model": eff_model,
                "is_demo_mode": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "tokens_used": None,
            }
            if run_id:
                done_payload["run_id"] = run_id
            yield done_payload
            return

        emitted_any = False
        try:
            meta_payload = {
                "mode": eff_mode,
                "provider": self.provider,
                "model": eff_model,
                "is_demo_mode": False,
                "fallback_used": False,
            }
            if run_id:
                meta_payload["run_id"] = run_id
            if citations:
                meta_payload["citations"] = citations
            yield {"meta": meta_payload}
            if citations:
                yield {"citations": citations}
            if self.provider == "ollama":
                stream_iter = self._stream_ollama(prompt, system_instruction, eff_model, cancel_check)
            elif self.provider == "openai":
                stream_iter = self._stream_openai_compat(
                    "openai",
                    "https://api.openai.com/v1/chat/completions",
                    prompt,
                    system_instruction,
                    eff_model,
                    cancel_check,
                )
            elif self.provider == "groq":
                stream_iter = self._stream_openai_compat(
                    "groq",
                    "https://api.groq.com/openai/v1/chat/completions",
                    prompt,
                    system_instruction,
                    eff_model,
                    cancel_check,
                )
            elif self.provider == "gemini":
                stream_iter = self._stream_gemini(prompt, system_instruction, eff_model, cancel_check)
            elif self.provider == "anthropic":
                stream_iter = self._stream_anthropic(prompt, system_instruction, eff_model, cancel_check)
            else:
                raise LLMProviderError(f"Unsupported LLM provider '{self.provider}'.")

            token_count = 0
            async for tok in stream_iter:
                emitted_any = True
                token_count += 1
                yield {"token": tok}

            if cancel_check and await cancel_check():
                return

            done_live: Dict[str, Any] = {
                "done": True,
                "provider": self.provider,
                "model": eff_model,
                "is_demo_mode": False,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "tokens_used": token_count or None,
            }
            if run_id:
                done_live["run_id"] = run_id
            yield done_live
        except Exception as exc:
            err_msg = str(exc) or type(exc).__name__
            if self.allow_fallback and not emitted_any:
                fb_meta: Dict[str, Any] = {
                    "mode": "demo",
                    "provider": "demo-deterministic",
                    "model": "deterministic-rule-engine-v1",
                    "is_demo_mode": True,
                    "fallback_used": True,
                    "fallback_reason": f"{self.provider} unavailable: {err_msg}",
                }
                if run_id:
                    fb_meta["run_id"] = run_id
                if citations:
                    fb_meta["citations"] = citations
                yield {"meta": fb_meta}
                if citations:
                    yield {"citations": citations}
                text = self._build_demo_narrative(prompt, context_data)
                async for chunk in self._stream_simulated_words(text, cancel_check, demo_delay_seconds):
                    yield {"token": chunk}
                if cancel_check and await cancel_check():
                    return
                fb_done: Dict[str, Any] = {
                    "done": True,
                    "provider": "demo-deterministic",
                    "model": "deterministic-rule-engine-v1",
                    "is_demo_mode": True,
                    "fallback_used": True,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "tokens_used": None,
                }
                if run_id:
                    fb_done["run_id"] = run_id
                yield fb_done
                return

            yield {
                "error": err_msg,
                "provider": self.provider,
                "model": eff_model,
                "code": "PROVIDER_ERROR",
            }
            err_done: Dict[str, Any] = {"done": True, "error": True, "provider": self.provider, "model": eff_model}
            if run_id:
                err_done["run_id"] = run_id
            yield err_done

    async def _stream_simulated_words(
        self,
        text: str,
        cancel_check: Optional[Callable[[], Awaitable[bool]]],
        delay_seconds: float,
    ) -> AsyncGenerator[str, None]:
        # Split preserving spaces and newlines so progressive rendering matches exact prose
        import re

        pieces = re.findall(r"\S+\s*|\n+", text)
        for piece in pieces:
            if cancel_check and await cancel_check():
                return
            yield piece
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)

    async def _stream_ollama(
        self,
        prompt: str,
        system_instruction: str,
        model: str,
        cancel_check: Optional[Callable[[], Awaitable[bool]]],
    ) -> AsyncGenerator[str, None]:
        base_url = get_runtime_llm_config()["ollama_base_url"]
        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=3.0)
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            async with client.stream(
                "POST",
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": f"System: {system_instruction}\nUser: {prompt}",
                    "stream": True,
                },
            ) as res:
                if res.status_code != 200:
                    body = (await res.aread()).decode("utf-8", errors="ignore")
                    raise LLMProviderError(f"Ollama returned HTTP {res.status_code}: {body[:200]}")
                async for line in res.aiter_lines():
                    if cancel_check and await cancel_check():
                        return
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):
                        raise LLMProviderError(str(chunk["error"]))
                    tok = chunk.get("response")
                    if tok:
                        yield tok
                    if chunk.get("done"):
                        return

    async def _stream_openai_compat(
        self,
        provider_name: str,
        endpoint_url: str,
        prompt: str,
        system_instruction: str,
        model: str,
        cancel_check: Optional[Callable[[], Awaitable[bool]]],
    ) -> AsyncGenerator[str, None]:
        api_key = get_cloud_api_key(provider_name)
        meta = CLOUD_PROVIDER_METADATA[provider_name]
        if not api_key:
            raise LLMProviderError(f"{meta['env_var']} is not configured.")

        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            async with client.stream(
                "POST",
                endpoint_url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "stream": True,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt},
                    ],
                },
            ) as res:
                if res.status_code == 429:
                    raise LLMProviderError(f"{meta['label']} rate limit (429) exceeded.")
                if res.status_code != 200:
                    body = (await res.aread()).decode("utf-8", errors="ignore")
                    raise LLMProviderError(f"{meta['label']} returned HTTP {res.status_code}: {body[:200]}")
                async for line in res.aiter_lines():
                    if cancel_check and await cancel_check():
                        return
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        return
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    delta = data.get("choices", [{}])[0].get("delta", {}).get("content")
                    if delta:
                        yield delta

    async def _stream_gemini(
        self,
        prompt: str,
        system_instruction: str,
        model: str,
        cancel_check: Optional[Callable[[], Awaitable[bool]]],
    ) -> AsyncGenerator[str, None]:
        api_key = get_cloud_api_key("gemini")
        if not api_key:
            raise LLMProviderError("GEMINI_API_KEY is not configured.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent"
        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            async with client.stream(
                "POST",
                url,
                params={"alt": "sse", "key": api_key},
                json={
                    "system_instruction": {"parts": [{"text": system_instruction}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                },
            ) as res:
                if res.status_code == 429:
                    raise LLMProviderError("Google Gemini rate limit (429) exceeded.")
                if res.status_code != 200:
                    body = (await res.aread()).decode("utf-8", errors="ignore")
                    raise LLMProviderError(f"Google Gemini returned HTTP {res.status_code}: {body[:200]}")
                async for line in res.aiter_lines():
                    if cancel_check and await cancel_check():
                        return
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload:
                        continue
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    for part in parts:
                        text = part.get("text")
                        if text:
                            yield text

    async def _stream_anthropic(
        self,
        prompt: str,
        system_instruction: str,
        model: str,
        cancel_check: Optional[Callable[[], Awaitable[bool]]],
    ) -> AsyncGenerator[str, None]:
        api_key = get_cloud_api_key("anthropic")
        if not api_key:
            raise LLMProviderError("ANTHROPIC_API_KEY is not configured.")

        timeout = httpx.Timeout(settings.LLM_TIMEOUT_SECONDS, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            async with client.stream(
                "POST",
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": model,
                    "max_tokens": 1024,
                    "stream": True,
                    "system": system_instruction,
                    "messages": [{"role": "user", "content": prompt}],
                },
            ) as res:
                if res.status_code == 429:
                    raise LLMProviderError("Anthropic rate limit (429) exceeded.")
                if res.status_code != 200:
                    body = (await res.aread()).decode("utf-8", errors="ignore")
                    raise LLMProviderError(f"Anthropic returned HTTP {res.status_code}: {body[:200]}")
                async for line in res.aiter_lines():
                    if cancel_check and await cancel_check():
                        return
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload:
                        continue
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    if data.get("type") == "content_block_delta":
                        text = data.get("delta", {}).get("text")
                        if text:
                            yield text
                    elif data.get("type") == "message_stop":
                        return
