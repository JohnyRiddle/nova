from nova_core.config import load_settings


def test_model_profiles_load_from_default_config() -> None:
    settings = load_settings()

    assert settings.model_profiles["fast"].provider == "ollama"
    assert settings.model_profiles["fast"].model == "qwen2.5:3b"
    assert settings.model_profiles["balanced"].model == "qwen2.5:7b-instruct"
    assert settings.model_profiles["coding"].model == "qwen2.5-coder:7b"
    assert settings.model_profiles["fallback"].provider == "dummy"


def test_cpu_first_llm_defaults() -> None:
    settings = load_settings()

    assert settings.llm.provider == "ollama"
    assert settings.llm.default_model == "qwen2.5:7b-instruct"
    assert settings.llm.timeout_seconds == 120
    assert settings.llm.max_tokens == 512
    assert settings.llm.temperature == 0.3
    assert settings.ollama.cpu_mode is True
