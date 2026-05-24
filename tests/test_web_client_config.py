import os

from nova_core.config import AppSettings, WebClientSettings, load_settings


def test_web_client_default_config_is_local_only() -> None:
    settings = AppSettings()

    assert settings.web_client.enabled is True
    assert settings.web_client.bind_local_only is True
    assert settings.web_client.default_route == "/web"
    assert settings.web_client.max_message_chars == 12000


def test_web_client_env_overrides(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
assistant:
  name: NOVA
web_client:
  enabled: true
  bind_local_only: true
  title: NOVA Web
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("NOVA_WEB_CLIENT_ENABLED", "false")
    monkeypatch.setenv("NOVA_WEB_CLIENT_BIND_LOCAL_ONLY", "false")
    monkeypatch.setenv("NOVA_WEB_CLIENT_TITLE", "NOVA Browser")
    monkeypatch.setenv("NOVA_WEB_CLIENT_REQUEST_TIMEOUT_SECONDS", "33")
    monkeypatch.setenv("NOVA_WEB_CLIENT_MAX_MESSAGE_CHARS", "777")
    monkeypatch.setenv("NOVA_WEB_CLIENT_SHOW_RUNTIME_STATUS", "false")
    monkeypatch.setenv("NOVA_WEB_CLIENT_SHOW_CONTROL_LINK", "false")

    settings = load_settings(config_path)

    assert settings.web_client.enabled is False
    assert settings.web_client.bind_local_only is False
    assert settings.web_client.title == "NOVA Browser"
    assert settings.web_client.request_timeout_seconds == 33
    assert settings.web_client.max_message_chars == 777
    assert settings.web_client.show_runtime_status is False
    assert settings.web_client.show_control_link is False


def test_web_client_settings_accepts_custom_values() -> None:
    settings = WebClientSettings(title="Jarvis Web", max_message_chars=500)

    assert settings.title == "Jarvis Web"
    assert settings.max_message_chars == 500


def test_chat_history_default_config() -> None:
    settings = AppSettings()

    assert settings.chat_history.enabled is True
    assert settings.chat_history.storage == "file"
    assert str(settings.chat_history.sessions_dir) == "conversations\\sessions" or str(settings.chat_history.sessions_dir) == "conversations/sessions"
    assert settings.chat_history.max_sessions == 200
