"""LLM provider protocol."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field


class LLMResponse(BaseModel):
    text: str
    provider: str
    model: str
    usage: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMProvider(Protocol):
    provider_name: str

    async def generate(
        self,
        prompt: str,
        context: dict | None = None,
    ) -> str:
        ...

    async def generate_response(
        self,
        prompt: str,
        context: dict | None = None,
    ) -> LLMResponse:
        ...
