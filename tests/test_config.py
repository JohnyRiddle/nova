from pathlib import Path

from nova_core.config import load_settings


def test_load_default_settings() -> None:
    settings = load_settings()

    assert settings.assistant.name == "NOVA"
    assert settings.assistant.language == "ru"
    assert settings.profile == "local"
    assert settings.security.local_only is True
    assert settings.security.require_confirmation_for_high_risk is True
    assert settings.llm.provider == "ollama"
    assert settings.llm.default_model == "qwen2.5:7b-instruct"
    assert settings.llm.timeout_seconds == 120
    assert settings.llm.max_tokens == 512
    assert settings.llm.allow_cloud is False
    assert settings.ollama.base_url == "http://127.0.0.1:11434"
    assert settings.ollama.cpu_mode is True
    assert settings.openai.api_key_env == "OPENAI_API_KEY"
    assert settings.voice.enabled is False
    assert settings.voice.stt_provider == "dummy"
    assert settings.voice.tts_provider == "dummy"
    assert settings.voice.wake_word_enabled is False
    assert settings.voice.input_mode == "manual"
    assert settings.voice.output_enabled is True
    assert settings.audit.enabled is True
    assert settings.identity.device_id_path == settings.nova_home / "config" / "device_identity.json"
    assert settings.memory.storage_path == settings.nova_home / "memory" / "memory.json"
    assert settings.audit.log_path == settings.nova_home / "audit" / "audit.jsonl"
    assert settings.tools.allowed_directories == [settings.nova_home / "workspace"]


def test_environment_override(monkeypatch) -> None:
    monkeypatch.setenv("NOVA_PROFILE", "test")
    monkeypatch.setenv("NOVA_AUDIT_ENABLED", "false")
    monkeypatch.setenv("NOVA_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("NOVA_LLM_ALLOW_CLOUD", "true")

    settings = load_settings()

    assert settings.profile == "test"
    assert settings.audit.enabled is False
    assert settings.llm.provider == "ollama"
    assert settings.llm.allow_cloud is True
