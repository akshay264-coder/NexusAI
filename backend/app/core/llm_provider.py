import os
from typing import Optional, Dict, Any
from pydantic import BaseModel
from backend.app.core.config import settings


class LLMResponse(BaseModel):
    content: str
    provider: str
    model: str
    tokens_used: int = 0
    is_demo_mode: bool = True


class LLMProvider:
    """Abstraction layer for language models supporting Demo, OpenAI, Anthropic, and Ollama."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.provider = (provider or settings.DEFAULT_LLM_PROVIDER).lower()
        self.model = model or "nexus-deterministic-demo-v1"
        self.demo_mode = settings.NEXUS_DEMO_MODE

    def generate(
        self,
        prompt: str,
        system_instruction: str = "You are a specialized enterprise risk intelligence agent.",
        context_data: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        """Generate response based on provider setting. If demo mode is active or keys are missing,

        returns structured deterministic output explicitly labeled as demo mode.
        """
        # If in Demo Mode or keys are absent, use deterministic grounded generator
        if self.demo_mode or self.provider == "demo":
            return self._generate_demo_response(prompt, system_instruction, context_data)

        # Ollama local inference
        if self.provider == "ollama":
            return self._generate_ollama_response(prompt, system_instruction)

        # OpenAI / Anthropic can be called if keys exist
        if self.provider == "openai" and settings.OPENAI_API_KEY:
            return self._generate_openai_response(prompt, system_instruction)

        if self.provider == "anthropic" and settings.ANTHROPIC_API_KEY:
            return self._generate_anthropic_response(prompt, system_instruction)

        # Default fallback to demo mode
        return self._generate_demo_response(prompt, system_instruction, context_data)

    def _generate_demo_response(
        self,
        prompt: str,
        system_instruction: str,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        """Produce grounded, deterministic narrative based on input domain findings."""
        ctx = context_data or {}
        agent_role = ctx.get("agent_role", "Intelligence Analyst")

        return LLMResponse(
            content=f"[DEMO MODE: Deterministic Grounded Synthesis]\n"
                    f"Agent Role: {agent_role}\n"
                    f"Synthesized evidence from deterministic calculations and knowledge graph topology.",
            provider="demo-deterministic",
            model="deterministic-rule-engine-v1",
            tokens_used=120,
            is_demo_mode=True,
        )

    def _generate_ollama_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        try:
            import httpx
            base_url = settings.OLLAMA_BASE_URL.rstrip("/")
            res = httpx.post(
                f"{base_url}/api/generate",
                json={
                    "model": self.model if self.model != "nexus-deterministic-demo-v1" else "llama3.2",
                    "prompt": f"System: {system_instruction}\nUser: {prompt}",
                    "stream": False,
                },
                timeout=30.0,
            )
            if res.status_code == 200:
                data = res.json()
                return LLMResponse(
                    content=data.get("response", ""),
                    provider="ollama",
                    model=self.model,
                    tokens_used=data.get("eval_count", 0),
                    is_demo_mode=False,
                )
        except Exception:
            pass
        return self._generate_demo_response(prompt, system_instruction, {"agent_role": "Ollama Fallback"})

    def _generate_openai_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        try:
            import httpx
            res = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": self.model if self.model != "nexus-deterministic-demo-v1" else "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=30.0,
            )
            if res.status_code == 200:
                data = res.json()
                content = data["choices"][0]["message"]["content"]
                tokens = data.get("usage", {}).get("total_tokens", 0)
                return LLMResponse(
                    content=content,
                    provider="openai",
                    model=self.model,
                    tokens_used=tokens,
                    is_demo_mode=False,
                )
        except Exception:
            pass
        return self._generate_demo_response(prompt, system_instruction, {"agent_role": "OpenAI Fallback"})

    def _generate_anthropic_response(self, prompt: str, system_instruction: str) -> LLMResponse:
        try:
            import httpx
            res = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": self.model if self.model != "nexus-deterministic-demo-v1" else "claude-3-5-sonnet-20241022",
                    "max_tokens": 1024,
                    "system": system_instruction,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30.0,
            )
            if res.status_code == 200:
                data = res.json()
                content = data["content"][0]["text"]
                tokens = data.get("usage", {}).get("input_tokens", 0) + data.get("usage", {}).get("output_tokens", 0)
                return LLMResponse(
                    content=content,
                    provider="anthropic",
                    model=self.model,
                    tokens_used=tokens,
                    is_demo_mode=False,
                )
        except Exception:
            pass
        return self._generate_demo_response(prompt, system_instruction, {"agent_role": "Anthropic Fallback"})
