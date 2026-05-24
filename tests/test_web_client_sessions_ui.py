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


def test_web_ui_contains_session_sidebar(tmp_path) -> None:
    html = make_client(tmp_path).get("/web").text

    assert "session-sidebar" in html
    assert "session-list" in html
    assert "new-chat-button" in html
    assert "delete-button" in html


def test_web_js_references_session_endpoints(tmp_path) -> None:
    js = make_client(tmp_path).get("/web/web.js").text

    assert 'fetchJson("/chat/sessions")' in js
    assert "session_id" in js
    assert "nova.web.active_session.v1" in js
    assert "nova.web.chat.v1" not in js
