import asyncio
import json
import socket
from urllib import error, request

import pytest

from apps.desktop.client.errors import (
    RuntimeClientInvalidResponseError,
    RuntimeClientTimeoutError,
    RuntimeServerUnavailableError,
)
from apps.desktop.client.server import ServerRuntimeClient


class FakeHTTPResponse:
    def __init__(self, payload: object) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        if isinstance(self.payload, bytes):
            return self.payload
        return json.dumps(self.payload).encode("utf-8")


def test_server_client_chat_success(monkeypatch) -> None:
    def fake_urlopen(req: request.Request, timeout: float):
        assert req.full_url == "http://127.0.0.1:8000/chat"
        assert req.get_method() == "POST"
        return FakeHTTPResponse(
            {"success": True, "response": "pong", "task_id": "task-1", "agent_id": "planner"}
        )

    monkeypatch.setattr("apps.desktop.client.server.request.urlopen", fake_urlopen)
    client = ServerRuntimeClient("http://127.0.0.1:8000")

    response = asyncio.run(client.send_message("ping"))

    assert response.text == "pong"
    assert response.mode == "server"
    assert response.metadata["task_id"] == "task-1"


def test_server_client_status_mapping(monkeypatch) -> None:
    def fake_urlopen(req: request.Request, timeout: float):
        return FakeHTTPResponse(
            {
                "runtime_id": "nova-laptop-main",
                "node_type": "laptop",
                "mode": "local",
                "remote_enabled": False,
                "server_connected": False,
                "capabilities": ["chat"],
                "llm": {"provider": "ollama", "model": "qwen2.5:7b", "available": True},
            }
        )

    monkeypatch.setattr("apps.desktop.client.server.request.urlopen", fake_urlopen)
    client = ServerRuntimeClient("http://127.0.0.1:8000")

    status = asyncio.run(client.get_status())

    assert status.available is True
    assert status.mode == "local"
    assert status.runtime["runtime_id"] == "nova-laptop-main"
    assert status.llm["provider"] == "ollama"


def test_server_unavailable(monkeypatch) -> None:
    def fake_urlopen(req: request.Request, timeout: float):
        raise error.URLError("connection refused")

    monkeypatch.setattr("apps.desktop.client.server.request.urlopen", fake_urlopen)
    client = ServerRuntimeClient("http://127.0.0.1:8000")

    with pytest.raises(RuntimeServerUnavailableError):
        asyncio.run(client.get_status())


def test_server_timeout(monkeypatch) -> None:
    def fake_urlopen(req: request.Request, timeout: float):
        raise socket.timeout()

    monkeypatch.setattr("apps.desktop.client.server.request.urlopen", fake_urlopen)
    client = ServerRuntimeClient("http://127.0.0.1:8000", timeout_seconds=0.1)

    with pytest.raises(RuntimeClientTimeoutError):
        asyncio.run(client.get_status())


def test_invalid_response(monkeypatch) -> None:
    def fake_urlopen(req: request.Request, timeout: float):
        return FakeHTTPResponse(b"not-json")

    monkeypatch.setattr("apps.desktop.client.server.request.urlopen", fake_urlopen)
    client = ServerRuntimeClient("http://127.0.0.1:8000")

    with pytest.raises(RuntimeClientInvalidResponseError):
        asyncio.run(client.get_status())
