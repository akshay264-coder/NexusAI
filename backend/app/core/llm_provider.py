import time
from typing import Any, Dict, Optional
import httpx
from pydantic import BaseModel
from backend.app.core.config import settings

# Transparent reference pricing ($ USD per 1K tokens blended/input-output estimate)
MODEL_PRICING_PER_1K_TOKENS: Dict[str, float] = {
    "gpt-4o-mini": 0.0004,
    "gpt-4o": 0.005,
    "claude-3-5-sonnet-latest": 0.006,
    "claude-3-haiku-20240307": 0.0006,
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
    """Production-hardened abstraction layer supporting Demo, OpenAI, Anthropic, and Ollama."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        allow_fallback: Optional[bool] = None,
    ):
        self.provider = (provider or settings.DEFAULT_LLM_PROVIDER).lower()
        self.model = model or "nexus-deterministic-demo-v1"
        self.demo_mode = settings.NEXUS_DEMO_MODE and self.provider == "demo"
        self.allow_fallback = (
            settings.ALLOW_LIVE_FALLBACK_TO_DEMO
            if allow_fallback is None
            else allow_fallback
        )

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

        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                return {
                    "provider": "openai",
                    "configured": False,
                    "reachable": False,
                    "status": "unconfigured",
                    "details": "OPENAI_API_KEY is not configured.",
                }
            return {
                "provider": "openai",
                "configured": True,
                "reachable": None,
                "status": "configured",
                "details": "OpenAI key configured (opt-in live verification required).",
            }

        if self.provider == "anthropic":
            if not settings.ANTHROPIC_API_KEY:
                return {
                    "provider": "anthropic",
                    "configured": False,
                    "reachable": False,
                    "status": "unconfigured",
                    "details": "ANTHROPIC_API_KEY is not configured.",
                }
            return {
                "provider": "anthropic",
                "configured": True,
                "reachable": None,
                "status": "configured",
                "details": "Anthropic key configured (opt-in live verification required).",
            }

        if self.provider == "ollama":
            try:
                res = httpx.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=1.5)
                if res.status_code == 200:
                    return {
                        "provider": "ollama",
                        "configured": True,
                        "reachable": True,
                        "status": "healthy",
                        "details": "Local Ollama daemon reachable.",
                    }
            except Exception:
                pass
            return {
                "provider": "ollama",
                "configured": True,
                "reachable": False,
                "status": "degraded",
                "details": "Ollama daemon unreachable at configured OLLAMA_BASE_URL.",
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
                    if not settings.OPENAI_API_KEY:
                        raise LLMProviderError("OPENAI_API_KEY is missing.")
                    return self._generate_openai_response(prompt, system_instruction)
                if self.provider == "anthropic":
                    if not settings.ANTHROPIC_API_KEY:
                        raise LLMProviderError("ANTHROPIC_API_KEY is missing.")
                    return self._generate_anthropic_response(prompt, system_instruction)
                raise LLMProviderError(f"Unsupported LLM provider '{self.provider}'.")
            except Exception as exc:
                last_err = exc
                if attempt < settings.LLM_MAX_RETRIES:
                    time.sleep(min(2.0, 0.25 * (2**attempt)))

        if self.allow_fallback:
            return self._generate_demo_response(prompt, system_instruction, context_data)
        raise LLMProviderError(f"External provider '{self.provider}' failed after retries: {last_err}")

    def _generate_demo_response(
        self,
        prompt: str,
        system_instruction: str,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        ctx = context_data or {}
        agent_role = ctx.get("agent_role", "Intelligence Analyst")
        return LLMResponse(
            content=(
                f"[DEMO MODE: Deterministic Grounded Synthesis]\n"
                f"Agent Role: {agent_role}\n"
                f"Synthesized evidence from deterministic calculations and knowledge graph topology."
            ),
            provider="demo-deterministic",
            model="deterministic-rule-engine-v1",
            tokens_used=None,
            estimated_cost_usd=None,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=True,
        )

    def _generate_ollama_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        t0 = time.perf_counter()
        base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        target_model = self.model if self.model != "nexus-deterministic-demo-v1" else "llama3.2"
        res = httpx.post(
            f"{base_url}/api/generate",
            json={
                "model": target_model,
                "prompt": f"System: {system_instruction}\nUser: {prompt}",
                "stream": False,
            },
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        res.raise_for_status()
        data = res.json()
        tokens = data.get("eval_count")
        return LLMResponse(
            content=data.get("response", ""),
            provider="ollama",
            model=target_model,
            tokens_used=tokens,
            estimated_cost_usd=0.0,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    def _generate_openai_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        t0 = time.perf_counter()
        target_model = self.model if self.model != "nexus-deterministic-demo-v1" else "gpt-4o-mini"
        res = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": target_model,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        if res.status_code == 429:
            raise LLMProviderError("OpenAI rate limit (429) exceeded.")
        res.raise_for_status()
        data = res.json()
        content = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens")
        return LLMResponse(
            content=content,
            provider="openai",
            model=target_model,
            tokens_used=tokens,
            estimated_cost_usd=estimate_cost_usd(target_model, tokens),
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            is_demo_mode=False,
        )

    def _generate_anthropic_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        t0 = time.perf_counter()
        target_model = self.model if self.model != "nexus-deterministic-demo-v1" else "claude-3-5-sonnet-latest"
        res = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY or "",
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": target_model,
                "max_tokens": 1024,
                "system": system_instruction,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=settings.LLM_TIMEOUT_SECONDS,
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
