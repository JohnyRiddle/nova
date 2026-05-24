import pytest
import jsonlines

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, MemorySettings, VoiceRuntimeSettings
from nova_core.voice.providers import DummySTTProvider


def make_client(tmp_path, *, enabled: bool = True):
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
        voice_runtime=VoiceRuntimeSettings(enabled=enabled, tts_provider="dummy"),
    )
    runtime = build_server_runtime(settings)
    return TestClient(create_app(runtime=runtime)), runtime


def test_voice_session_status_works(tmp_path) -> None:
    client, _ = make_client(tmp_path)

    response = client.get("/voice/session/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["enabled"] is True
    assert payload["state"] == "idle"


def test_voice_session_start_and_stop_work(tmp_path) -> None:
    client, _ = make_client(tmp_path)

    assert client.post("/voice/session/start").json()["state"] == "idle"
    assert client.post("/voice/session/stop").json()["state"] == "stopped"


def test_voice_push_to_talk_uses_chat_runtime(tmp_path) -> None:
    client, _ = make_client(tmp_path)

    response = client.post("/voice/push-to-talk", json={"text_hint": "hello", "speak": True})

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["transcript"] == "hello"
    assert payload["response_text"]
    assert payload["session_id"]
    assert payload["metadata"]["stt_provider"] == "dummy"
    assert payload["tts"]["metadata"]["provider"] == "dummy"
    assert payload["tts"]["metadata"]["fallback_used"] is False


def test_voice_push_to_talk_accepts_audio_path(tmp_path) -> None:
    client, _ = make_client(tmp_path)
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"fake")

    response = client.post("/voice/push-to-talk", json={"audio_path": str(audio), "speak": False})

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["transcript"] == "speech"
    assert payload["metadata"]["audio_input"] == "file"


def test_voice_push_to_talk_multipart_upload_success(tmp_path, monkeypatch) -> None:
    client, runtime = make_client(tmp_path)
    captured = {}

    def fake_transcribe(audio=None, *, text_hint=None, audio_path=None):
        captured["audio_path"] = audio_path
        assert audio_path is not None
        assert str(audio_path).endswith(".webm")
        return "uploaded speech"

    monkeypatch.setattr(runtime.voice_runtime.stt_provider, "transcribe", fake_transcribe)

    response = client.post(
        "/voice/push-to-talk",
        files={"file": ("speech.webm", b"fake audio", "audio/webm")},
        data={"speak": "false"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["transcript"] == "uploaded speech"
    assert payload["metadata"]["audio_input"] == "file"
    assert captured["audio_path"] is not None


def test_voice_push_to_talk_multipart_missing_file_rejected(tmp_path) -> None:
    client, _ = make_client(tmp_path)

    response = client.post("/voice/push-to-talk", data={"speak": "false"})

    assert response.status_code in {400, 422}


def test_voice_push_to_talk_multipart_invalid_extension_rejected(tmp_path) -> None:
    client, _ = make_client(tmp_path)

    response = client.post(
        "/voice/push-to-talk",
        files={"file": ("speech.txt", b"fake audio", "audio/webm")},
        data={"speak": "false"},
    )

    assert response.status_code == 400
    assert "Unsupported audio file extension" in response.text


def test_voice_push_to_talk_multipart_too_large_rejected(tmp_path) -> None:
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
        voice_runtime=VoiceRuntimeSettings(enabled=True, tts_provider="dummy", max_upload_bytes=5),
    )
    runtime = build_server_runtime(settings)
    client = TestClient(create_app(runtime=runtime))

    response = client.post(
        "/voice/push-to-talk",
        files={"file": ("speech.webm", b"fake audio that is too large", "audio/webm")},
        data={"speak": "false"},
    )

    assert response.status_code == 413


def test_voice_upload_path_not_leaked_to_audit(tmp_path, monkeypatch) -> None:
    client, runtime = make_client(tmp_path)

    def fake_transcribe(audio=None, *, text_hint=None, audio_path=None):
        return "uploaded speech"

    monkeypatch.setattr(runtime.voice_runtime.stt_provider, "transcribe", fake_transcribe)

    response = client.post(
        "/voice/push-to-talk",
        files={"file": ("speech.webm", b"fake audio", "audio/webm")},
        data={"speak": "false"},
    )

    assert response.status_code == 200
    with jsonlines.open(runtime.audit_logger.path) as reader:
        records = list(reader)
    assert "voice_upload_" not in str(records)


def test_voice_push_to_talk_disabled_returns_403(tmp_path) -> None:
    client, _ = make_client(tmp_path, enabled=False)

    response = client.post("/voice/push-to-talk", json={"text_hint": "hello"})

    assert response.status_code == 403
