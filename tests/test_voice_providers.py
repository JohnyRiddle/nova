import asyncio
import builtins

import pytest

from nova_core.config import AppSettings, VoiceSettings
from nova_core.voice import DummySTTProvider, DummyTTSProvider, create_stt_provider, create_tts_provider
from nova_core.voice.errors import VoiceProviderError


def test_dummy_provider_factory_works() -> None:
    settings = AppSettings()

    assert isinstance(create_stt_provider(settings), DummySTTProvider)
    assert isinstance(create_tts_provider(settings), DummyTTSProvider)


def test_unknown_stt_provider_safe_error() -> None:
    settings = AppSettings(voice=VoiceSettings(stt_provider="missing"))

    with pytest.raises(VoiceProviderError):
        create_stt_provider(settings)


def test_unknown_tts_provider_safe_error() -> None:
    settings = AppSettings(voice=VoiceSettings(tts_provider="missing"))

    with pytest.raises(VoiceProviderError):
        create_tts_provider(settings)


def test_faster_whisper_import_missing_gives_safe_error(tmp_path, monkeypatch) -> None:
    settings = AppSettings(voice=VoiceSettings(stt_provider="faster_whisper"))
    provider = create_stt_provider(settings)
    audio = tmp_path / "speech.wav"
    audio.write_bytes(b"not real audio")
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "faster_whisper":
            raise ImportError("missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(VoiceProviderError):
        asyncio.run(provider.transcribe(str(audio)))


def test_silero_torch_import_missing_gives_safe_error(monkeypatch) -> None:
    settings = AppSettings(voice=VoiceSettings(tts_provider="silero"))
    provider = create_tts_provider(settings)
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "torch":
            raise ImportError("missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(VoiceProviderError):
        asyncio.run(provider.speak("hello"))


def test_app_imports_without_heavy_voice_dependencies() -> None:
    import apps.desktop.app as desktop_app

    assert desktop_app.NovaDesktopApp is not None
