import asyncio
import builtins

import pytest

from nova_core.config import AppSettings, VoiceSettings
from nova_core.voice import DummyMicrophoneRecorder, SoundDeviceMicrophoneRecorder, create_microphone_recorder
from nova_core.voice.audio_files import create_recording_path, safe_delete_recording, validate_recording_duration
from nova_core.voice.errors import VoiceProviderError


def test_dummy_recorder_creates_wav_file(tmp_path) -> None:
    recorder = DummyMicrophoneRecorder()
    output = tmp_path / "recording.wav"

    path = asyncio.run(recorder.record_to_file(1, output, 16000, 1))

    assert path == output
    assert path.exists()
    assert path.suffix == ".wav"
    assert path.stat().st_size > 0


def test_create_recording_path_uses_wav_and_creates_dir(tmp_path) -> None:
    path = create_recording_path(tmp_path / "recordings")

    assert path.parent.exists()
    assert path.suffix == ".wav"


def test_validate_recording_duration_bounds() -> None:
    assert validate_recording_duration(5, 30) == 5
    with pytest.raises(VoiceProviderError):
        validate_recording_duration(0, 30)
    with pytest.raises(VoiceProviderError):
        validate_recording_duration(31, 30)


def test_safe_delete_recording(tmp_path) -> None:
    path = tmp_path / "recording.wav"
    path.write_bytes(b"audio")

    assert safe_delete_recording(path) is True
    assert path.exists() is False


def test_microphone_factory_dummy_works() -> None:
    settings = AppSettings(voice=VoiceSettings(microphone_provider="dummy"))

    assert isinstance(create_microphone_recorder(settings), DummyMicrophoneRecorder)


def test_unknown_microphone_provider_safe_error() -> None:
    settings = AppSettings(voice=VoiceSettings(microphone_provider="missing"))

    with pytest.raises(VoiceProviderError):
        create_microphone_recorder(settings)


def test_missing_sounddevice_gives_safe_error(tmp_path, monkeypatch) -> None:
    recorder = SoundDeviceMicrophoneRecorder()
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name in {"sounddevice", "soundfile"}:
            raise ImportError("missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(VoiceProviderError):
        asyncio.run(recorder.record_to_file(1, tmp_path / "recording.wav", 16000, 1))
