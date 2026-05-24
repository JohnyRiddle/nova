"""Optional OpenAI provider."""

from __future__ import annotations

import os

from nova_core.llm.errors import LLMConfigurationError, LLMProviderError


class OpenAIProvider:
    provider_name = "openai"

    def __init__(
        self,
        *,
        model: str,
        api_key_env: str = "OPENAI_API_KEY",
        allow_cloud: bool = False,
    ) -> None:
        self.model = model
        self.api_key_env = api_key_env
        self.allow_cloud = allow_cloud

    async def generate(self, prompt: str, context: dict | None = None) -> str:
        if not self.allow_cloud:
            raise LLMConfigurationError("Cloud LLM provider is disabled by configuration.")

        api_key = os.getenv(self.api_key_env)
        if not api_key:
            raise LLMConfigurationError(f"Missing OpenAI API key env var: {self.api_key_env}")

        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise LLMConfigurationError("OpenAI package is not installed.") from exc

        try:
            client = AsyncOpenAI(api_key=api_key)
            response = await client.responses.create(
                model=self.model,
                input=prompt,
            )
        except Exception as exc:
            raise LLMProviderError("OpenAI request failed.") from exc

        text = getattr(response, "output_text", None)
        if not isinstance(text, str) or not text:
            raise LLMProviderError("OpenAI response did not contain generated text.")
        return text
