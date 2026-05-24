import asyncio

from nova_core.config import AppSettings, VoiceRuntimeSettings
from nova_core.voice.errors import VoiceProviderError
from nova_core.voice.providers import DummySTTProvider, DummyTTSProvider
from nova_core.voice.runtime import VoiceRuntime


class FailingTTSProvider:
    name = "system"

    def synthesize(self, text):
        raise VoiceProviderError("pyttsx3 is not installed")


async def fake_chat(message: str, session_id: str | None, source: str):
    return {"response": "voice answer", "session_id": session_id or "session_voice"}


def test_tts_failure_falls_back_to_dummy() -> None:
    settings = AppSettings(
        voice_runtime=VoiceRuntimeSettings(
            tts_provider="system",
            tts_fallback_enabled=True,
            tts_fallback_provider="dummy",
        )
    )
    runtime = VoiceRuntime(
        settings=settings,
        stt_provider=DummySTTProvider(),
        tts_provider=FailingTTSProvider(),
        fallback_tts_provider=DummyTTSProvider(),
        chat_callable=fake_chat,
    )

    result = asyncio.run(runtime.push_to_talk(text_hint="hello"))

    assert result.success is True
    assert result.tts is not None
    assert result.tts.metadata["provider"] == "dummy"
    assert result.tts.metadata["fallback_used"] is True
    assert result.tts.metadata["original_provider"] == "system"


def test_tts_failure_without_fallback_returns_safe_error() -> None:
    settings = AppSettings(
        voice_runtime=VoiceRuntimeSettings(
            tts_provider="system",
            tts_fallback_enabled=False,
        )
    )
    runtime = VoiceRuntime(
        settings=settings,
        stt_provider=DummySTTProvider(),
        tts_provider=FailingTTSProvider(),
        fallback_tts_provider=None,
        chat_callable=fake_chat,
    )

    result = asyncio.run(runtime.push_to_talk(text_hint="hello"))

    assert result.success is False
    assert result.state == "error"
    assert result.metadata["error_category"] == "VoiceProviderError"
