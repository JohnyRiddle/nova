import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import (
    AppSettings,
    AuditSettings,
    IdentitySettings,
    LLMSettings,
    MemorySettings,
    RuntimeApiSettings,
    WebClientSettings,
)


def make_client(tmp_path, *, enabled: bool = True, host: str = "127.0.0.1") -> TestClient:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host=host, api_prefix=""),
        web_client=WebClientSettings(enabled=enabled, title="NOVA Web Test"),
    )
    return TestClient(create_app(settings=settings))


def test_web_route_returns_html(tmp_path) -> None:
    response = make_client(tmp_path).get("/web")

    assert response.status_code == 200
    assert "NOVA Web" in response.text
    assert "message-list" in response.text
    assert "message-input" in response.text
    assert "send-button" in response.text
    assert "/control" in response.text


def test_web_client_disabled_behavior(tmp_path) -> None:
    response = make_client(tmp_path, enabled=False).get("/web")

    assert response.status_code == 404


def test_web_client_local_only_policy(tmp_path) -> None:
    with pytest.raises(Exception, match="local-only|127.0.0.1|binds only"):
        make_client(tmp_path, host="0.0.0.0")
