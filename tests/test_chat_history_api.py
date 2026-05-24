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


def test_chat_session_crud_api(tmp_path) -> None:
    client = make_client(tmp_path)

    created = client.post("/chat/sessions", json={"title": "Test"}).json()
    session_id = created["session_id"]

    assert client.get("/chat/sessions").json()["sessions"][0]["id"] == session_id
    assert client.get(f"/chat/sessions/{session_id}").json()["title"] == "Test"
    assert client.post(f"/chat/sessions/{session_id}/clear").json()["cleared"] is True
    assert client.delete(f"/chat/sessions/{session_id}").json()["deleted"] is True


def test_chat_session_path_traversal_rejected(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/chat/sessions/..%2Fevil")

    assert response.status_code in {400, 404}
