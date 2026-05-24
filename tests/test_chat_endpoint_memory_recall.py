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


def test_chat_response_includes_memory_metadata(tmp_path) -> None:
    client = make_client(tmp_path)
    node = client.post(
        "/memory/nodes",
        json={"type": "device", "title": "NOVA Server", "content": "2x Xeon, no GPU", "tags": ["server"]},
    ).json()

    response = client.post("/chat", json={"message": "Tell me about NOVA Server", "source": "web"})

    payload = response.json()
    assert payload["memory"]["used"] is True
    assert payload["memory"]["nodes"][0]["id"] == node["id"]
    assert payload["metadata"]["memory"]["used"] is True
    session = client.get(f"/chat/sessions/{payload['session_id']}").json()
    assistant_message = session["messages"][-1]
    assert assistant_message["role"] == "assistant"
    assert assistant_message["metadata"]["memory"]["used"] is True
    assert assistant_message["metadata"]["memory"]["nodes"][0]["id"] == node["id"]
