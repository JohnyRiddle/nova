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
)


def make_settings(tmp_path) -> AppSettings:
    return AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )


def test_control_health_full(tmp_path) -> None:
    client = TestClient(create_app(settings=make_settings(tmp_path)))

    response = client.get("/control/health/full")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["checks"]["server_running"]["ok"] is True
    assert payload["checks"]["runtime_initialized"]["ok"] is True
    assert payload["checks"]["config_loaded"]["ok"] is True
    assert payload["checks"]["nova_home_available"]["ok"] is True
    assert payload["checks"]["tools_registry_loaded"]["ok"] is True
    assert payload["checks"]["capability_registry_loaded"]["ok"] is True
    assert payload["checks"]["chat_history_enabled"]["ok"] is True
    assert payload["checks"]["chat_sessions_dir_available"]["ok"] is True
    assert payload["checks"]["chat_sessions_dir_writable"]["ok"] is True
    assert payload["tools_registered"] >= 6


def test_control_panel_local_only_policy(tmp_path) -> None:
    settings = make_settings(tmp_path)
    settings.runtime_api.host = "0.0.0.0"

    with pytest.raises(Exception, match="local-only|127.0.0.1|binds only"):
        create_app(settings=settings)


def test_default_config_is_local_only() -> None:
    settings = AppSettings()

    assert settings.runtime_api.host == "127.0.0.1"
    assert settings.control_panel.bind_local_only is True
