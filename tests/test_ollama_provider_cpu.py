import asyncio
import json
import socket
from urllib import error

import pytest

from nova_core.llm import OllamaProvider
from nova_core.llm.errors import LLMModelNotFoundError, LLMProviderError, LLMTimeoutError


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_ollama_health_success(monkeypatch) -> None:
    monkeypatch.setattr(
        "nova_core.llm.ollama.request.urlopen",
        lambda *args, **kwargs: Response({"models": [{"name": "qwen2.5:7b-instruct"}]}),
    )
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model="qwen2.5:7b-instruct", cpu_mode=True)

    health = asyncio.run(provider.health_check())

    assert health["available"] is True
    assert health["cpu_mode"] is True
    assert health["models"] == ["qwen2.5:7b-instruct"]


def test_ollama_chat_completion_structured_response(monkeypatch) -> None:
    def fake_urlopen(req, timeout):
        if req.full_url.endswith("/api/tags"):
            return Response({"models": [{"name": "qwen2.5:7b-instruct"}]})
        return Response({"message": {"content": "local answer"}})

    monkeypatch.setattr("nova_core.llm.ollama.request.urlopen", fake_urlopen)
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model="qwen2.5:7b-instruct")

    response = asyncio.run(provider.generate_response("hello"))

    assert response.text == "local answer"
    assert response.provider == "ollama"
    assert response.model == "qwen2.5:7b-instruct"
    assert response.metadata["local"] is True
    assert response.metadata["cpu_mode"] is True
    assert "latency_ms" in response.metadata


def test_ollama_connection_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        "nova_core.llm.ollama.request.urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(error.URLError("offline")),
    )
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model="qwen2.5:7b-instruct")

    with pytest.raises(LLMProviderError):
        asyncio.run(provider.health_check())


def test_ollama_timeout_handling(monkeypatch) -> None:
    monkeypatch.setattr(
        "nova_core.llm.ollama.request.urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(socket.timeout("slow")),
    )
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model="qwen2.5:7b-instruct", timeout_seconds=120)

    with pytest.raises(LLMTimeoutError):
        asyncio.run(provider.generate_response("hello"))


def test_ollama_model_not_found(monkeypatch) -> None:
    monkeypatch.setattr(
        "nova_core.llm.ollama.request.urlopen",
        lambda *args, **kwargs: Response({"models": [{"name": "qwen2.5:3b"}]}),
    )
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", model="qwen2.5:7b-instruct")

    with pytest.raises(LLMModelNotFoundError):
        asyncio.run(provider.generate_response("hello"))
