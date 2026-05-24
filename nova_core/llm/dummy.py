"""Dummy LLM provider for tests and local development."""

from __future__ import annotations

from nova_core.llm.base import LLMResponse


class DummyProvider:
    provider_name = "dummy"
    model = "dummy"

    async def generate(self, prompt: str, context: dict | None = None) -> str:
        return (await self.generate_response(prompt, context=context)).text

    async def generate_response(self, prompt: str, context: dict | None = None) -> LLMResponse:
        return LLMResponse(
            text=f"NOVA mock response: {prompt}",
            provider=self.provider_name,
            model=self.model,
            metadata={"local": True, "mock": True},
        )
