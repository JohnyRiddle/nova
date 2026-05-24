import asyncio
import json
from urllib import error

import pytest

from nova_core.llm import DummyProvider, OllamaProvider, OpenAIProvider
from nova_core.llm.errors import LLMConfigurationError, LLMProviderError


def test_dummy_provider_returns_mock_response() -> None:
    provider = DummyProvider()

    response = asyncio.run(provider.generate("hello"))

    assert response == "NOVA mock response: hello"


def test_openai_provider_denies_when_cloud_disabled() -> None:
    provider = OpenAIProvider(model="gpt-4o-mini", allow_cloud=False)

    with pytest.raises(LLMConfigurationError):
        asyncio.run(provider.generate("hello"))


def test_openai_provider_requires_env_key(monkeypatch) -> None:
    monkeypatch.delenv("NOVA_TEST_OPENAI_KEY", raising=False)
    provider = OpenAIProvider(
        model="gpt-4o-mini",
        api_key_env="NOVA_TEST_OPENAI_KEY",
        allow_cloud=True,
    )

    with pytest.raises(LLMConfigurationError):
        asyncio.run(provider.generate("hello"))


def test_ollama_provider_wraps_connection_errors(monkeypatch) -> None:
    def raise_url_error(*args, **kwargs):
        raise error.URLError("offline")

    monkeypatch.setattr("nova_core.llm.ollama.request.urlopen", raise_url_error)
    provider = OllamaProvider(base_url="http://localhost:11434", model="llama3.1")

    with pytest.raises(LLMProviderError):
        asyncio.run(provider.generate("hello"))


def test_ollama_provider_parses_response(monkeypatch) -> None:
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps({"models": [{"name": "llama3.1"}]}).encode("utf-8")

    monkeypatch.setattr("nova_core.llm.ollama.request.urlopen", lambda *args, **kwargs: Response())
    provider = OllamaProvider(base_url="http://localhost:11434", model="llama3.1")

    class ChatResponse(Response):
        def read(self):
            return json.dumps({"message": {"content": "local answer"}}).encode("utf-8")

    calls = []

    def fake_urlopen(req, timeout):
        calls.append(req.full_url)
        return Response() if req.full_url.endswith("/api/tags") else ChatResponse()

    monkeypatch.setattr("nova_core.llm.ollama.request.urlopen", fake_urlopen)
    provider = OllamaProvider(base_url="http://localhost:11434", model="llama3.1")

    response = asyncio.run(provider.generate("hello"))

    assert response == "local answer"
