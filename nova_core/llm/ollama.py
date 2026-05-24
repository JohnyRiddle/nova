"""CPU-first local Ollama provider."""

from __future__ import annotations

import asyncio
import json
import socket
import time
from typing import Any
from urllib import error, request

from nova_core.llm.base import LLMResponse
from nova_core.llm.errors import LLMModelNotFoundError, LLMProviderError, LLMResponseError, LLMTimeoutError


class OllamaProvider:
    provider_name = "ollama"

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 120.0,
        max_tokens: int = 512,
        temperature: float = 0.3,
        health_endpoint: str = "/api/tags",
        chat_endpoint: str = "/api/chat",
        generate_endpoint: str = "/api/generate",
        cpu_mode: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.health_endpoint = health_endpoint
        self.chat_endpoint = chat_endpoint
        self.generate_endpoint = generate_endpoint
        self.cpu_mode = cpu_mode

    async def health_check(self) -> dict[str, Any]:
        return await asyncio.to_thread(self._health_check_sync)

    async def list_models(self) -> list[str]:
        health = await self.health_check()
        return list(health.get("models", []))

    async def generate(self, prompt: str, context: dict | None = None) -> str:
        return (await self.generate_response(prompt, context=context)).text

    async def generate_response(self, prompt: str, context: dict | None = None) -> LLMResponse:
        return await asyncio.to_thread(self._chat_sync, prompt, context or {})

    def _health_check_sync(self) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            data = self._request_json("GET", self.health_endpoint)
        except LLMProviderError:
            raise
        models = []
        for item in data.get("models", []):
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                models.append(item["name"])
        return {
            "available": True,
            "provider": self.provider_name,
            "model": self.model,
            "models": models,
            "cpu_mode": self.cpu_mode,
            "base_url": self.base_url,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }

    def _chat_sync(self, prompt: str, context: dict[str, Any]) -> LLMResponse:
        self._ensure_model_available()
        started = time.perf_counter()
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "num_predict": self.max_tokens,
                "temperature": self.temperature,
            },
        }
        data = self._request_json("POST", self.chat_endpoint, payload)
        message = data.get("message") or {}
        text = message.get("content")
        if not isinstance(text, str):
            raise LLMResponseError("Ollama chat response did not contain generated text.")
        return LLMResponse(
            text=text,
            provider=self.provider_name,
            model=self.model,
            usage=None,
            metadata={
                "local": True,
                "cpu_mode": self.cpu_mode,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
            },
        )

    def _generate_sync(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": self.max_tokens,
                "temperature": self.temperature,
            },
        }
        data = self._request_json("POST", self.generate_endpoint, payload)
        text = data.get("response")
        if not isinstance(text, str):
            raise LLMResponseError("Ollama generate response did not contain generated text.")
        return text

    def _ensure_model_available(self) -> None:
        health = self._health_check_sync()
        if health["models"] and self.model not in health["models"]:
            raise LLMModelNotFoundError(f"Ollama model is not available locally: {self.model}")

    def _request_json(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        http_request = request.Request(
            f"{self.base_url}{endpoint}",
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with request.urlopen(http_request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except socket.timeout as exc:
            raise LLMTimeoutError(f"Local CPU inference timed out after {int(self.timeout_seconds)} seconds") from exc
        except TimeoutError as exc:
            raise LLMTimeoutError(f"Local CPU inference timed out after {int(self.timeout_seconds)} seconds") from exc
        except error.HTTPError as exc:
            if exc.code == 404:
                raise LLMModelNotFoundError(f"Ollama model is not available locally: {self.model}") from exc
            raise LLMProviderError("Ollama returned an HTTP error.") from exc
        except error.URLError as exc:
            raise LLMProviderError("Ollama is not reachable") from exc
        except json.JSONDecodeError as exc:
            raise LLMResponseError("Ollama returned an invalid JSON response.") from exc
