import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, MemorySettings


def make_client(tmp_path):
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
    )
    runtime = build_server_runtime(settings)
    return TestClient(create_app(runtime=runtime))


def test_control_overview_includes_voice_runtime(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/overview")

    assert response.status_code == 200
    payload = response.json()
    assert payload["voice_runtime"]["enabled"] is True
    assert payload["voice_runtime"]["mode"] == "push_to_talk"
    assert payload["voice_runtime"]["stt_provider"] == "dummy"
    assert payload["voice_runtime"]["stt_whisper_cpp_enabled"] is True
    assert payload["voice_runtime"]["stt_whisper_cpp_language"] == "ru"
    assert payload["voice_runtime"]["tts_provider"] == "system"
    assert payload["voice_runtime"]["tts_fallback_enabled"] is True
    assert payload["voice_runtime"]["tts_fallback_provider"] == "dummy"


def test_control_health_includes_voice_checks(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/health/full")

    assert response.status_code == 200
    checks = response.json()["checks"]
    assert "voice_runtime_enabled" in checks
    assert "voice_stt_provider_configured" in checks
    assert "voice_tts_provider_configured" in checks
    assert "voice_runtime_status_available" in checks
    assert "stt_provider_configured" in checks
    assert "stt_whisper_cpp_configured" in checks
    assert "tts_provider_configured" in checks
    assert "tts_fallback_configured" in checks
    assert "tts_system_enabled" in checks
    assert "tts_system_engine_configured" in checks
