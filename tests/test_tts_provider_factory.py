import pytest

from nova_core.config import AppSettings, VoiceRuntimeSettings
from nova_core.voice.errors import VoiceProviderError
from nova_core.voice.providers import DummyTTSProvider, SystemTTSProvider, WhisperCppSTTProvider, create_runtime_stt_provider, create_runtime_tts_provider


def test_runtime_tts_factory_creates_dummy() -> None:
    settings = AppSettings(voice_runtime=VoiceRuntimeSettings(tts_provider="dummy"))

    assert isinstance(create_runtime_tts_provider(settings), DummyTTSProvider)


def test_runtime_tts_factory_creates_system() -> None:
    settings = AppSettings(voice_runtime=VoiceRuntimeSettings(tts_provider="system"))

    assert isinstance(create_runtime_tts_provider(settings), SystemTTSProvider)


def test_runtime_tts_factory_unknown_provider_error() -> None:
    settings = AppSettings(voice_runtime=VoiceRuntimeSettings(tts_provider="missing"))

    with pytest.raises(VoiceProviderError, match="Unknown voice runtime TTS provider"):
        create_runtime_tts_provider(settings)


def test_runtime_stt_factory_creates_whisper_cpp() -> None:
    settings = AppSettings(voice_runtime=VoiceRuntimeSettings(stt_provider="whisper_cpp"))

    assert isinstance(create_runtime_stt_provider(settings), WhisperCppSTTProvider)
