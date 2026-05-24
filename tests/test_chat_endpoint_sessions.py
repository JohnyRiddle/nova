import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings, RuntimeApiSettings


def make_client(tmp_path) -> TestClient:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    return TestClient(create_app(settings=settings))


def test_chat_without_session_id_auto_creates_session(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.post("/chat", json={"message": "hello", "source": "web"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["session_id"].startswith("session_")
    assert payload["response"]
    session = client.get(f"/chat/sessions/{payload['session_id']}").json()
    assert [message["role"] for message in session["messages"]] == ["user", "assistant"]


def test_chat_with_session_id_stores_messages(tmp_path) -> None:
    client = make_client(tmp_path)
    session_id = client.post("/chat/sessions", json={}).json()["session_id"]

    response = client.post("/chat", json={"message": "hello", "source": "web", "session_id": session_id})

    assert response.status_code == 200
    assert response.json()["session_id"] == session_id
    session = client.get(f"/chat/sessions/{session_id}").json()
    assert len(session["messages"]) == 2


def test_chat_backward_compatible_response(tmp_path) -> None:
    response = make_client(tmp_path).post("/chat", json={"message": "hello"})

    payload = response.json()
    assert {"success", "response", "task_id", "agent_id", "error"} <= set(payload)
