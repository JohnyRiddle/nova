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
    OpenAISettings,
    RuntimeApiSettings,
)


def test_control_config_redacts_secrets(tmp_path) -> None:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        openai=OpenAISettings(api_key_env="OPENAI_API_KEY"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    client = TestClient(create_app(settings=settings))

    response = client.get("/control/config")

    assert response.status_code == 200
    payload = response.json()
    assert payload["openai"]["api_key_env"] == "***"
    assert "OPENAI_API_KEY" not in str(payload)
    assert payload["llm"]["provider"] == "dummy"


def test_control_config_redacts_nested_secret_like_keys(tmp_path) -> None:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    client = TestClient(create_app(settings=settings))
    service = client.app.state.control_service

    redacted = service._redact(
        {"nested": {"SECRET_KEY": "secret", "telegram_bot_token": "token", "regular": "visible"}}
    )

    assert redacted["nested"]["SECRET_KEY"] == "***"
    assert redacted["nested"]["telegram_bot_token"] == "***"
    assert redacted["nested"]["regular"] == "visible"


def test_control_config_can_be_hidden(tmp_path) -> None:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    settings.control_panel.expose_config = False
    client = TestClient(create_app(settings=settings))

    response = client.get("/control/config")

    assert response.status_code == 403
    assert response.json()["detail"] == "Control config exposure is disabled"
