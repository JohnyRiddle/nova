import asyncio

import pytest

from nova_core.config import AppSettings, VoiceRuntimeSettings
from nova_core.voice.providers import DummySTTProvider, DummyTTSProvider
from nova_core.voice.runtime import VoiceRuntime


async def fake_chat(message: str, session_id: str | None, source: str):
    return {
        "response": f"heard: {message}",
        "session_id": session_id or "session_voice",
        "metadata": {"source": source},
    }


def make_runtime(**voice_runtime_overrides) -> VoiceRuntime:
    settings = AppSettings(voice_runtime=VoiceRuntimeSettings(**voice_runtime_overrides))
    return VoiceRuntime(
        settings=settings,
        stt_provider=DummySTTProvider(),
        tts_provider=DummyTTSProvider(),
        chat_callable=fake_chat,
    )


def test_dummy_runtime_stt_transcribes_text_hint() -> None:
    provider = DummySTTProvider()

    assert provider.transcribe(text_hint="hello") == "hello"


def test_dummy_runtime_tts_returns_synthesis_result() -> None:
    provider = DummyTTSProvider()
    result = provider.synthesize("hello")

    assert result.text == "hello"
    assert result.metadata["spoken"] is False


def test_voice_runtime_initial_state() -> None:
    runtime = make_runtime()

    status = runtime.status()

    assert status.enabled is True
    assert status.state == "idle"
    assert status.mode == "push_to_talk"


def test_start_and_stop_session() -> None:
    runtime = make_runtime()

    started = asyncio.run(runtime.start_session())
    started_state = started.state
    stopped = asyncio.run(runtime.stop_session())

    assert started_state == "idle"
    assert stopped.state == "stopped"


def test_push_to_talk_success_preserves_session_id() -> None:
    runtime = make_runtime()

    result = asyncio.run(runtime.push_to_talk(text_hint="привет", session_id="session_existing"))

    assert result.success is True
    assert result.transcript == "привет"
    assert result.response_text == "heard: привет"
    assert result.session_id == "session_existing"
    assert result.tts is not None
    assert result.state == "idle"


def test_push_to_talk_accepts_audio_path(tmp_path) -> None:
    runtime = make_runtime()
    audio = tmp_path / "hello.wav"
    audio.write_bytes(b"fake")

    result = asyncio.run(runtime.push_to_talk(audio_path=audio))

    assert result.success is True
    assert result.transcript == "hello"
    assert result.metadata["audio_input"] == "file"


def test_push_to_talk_empty_transcript_is_safe_error() -> None:
    runtime = make_runtime()

    result = asyncio.run(runtime.push_to_talk(text_hint=""))

    assert result.success is False
    assert result.state == "error"
    assert result.error == "Voice request failed safely."


def test_push_to_talk_transcript_max_length() -> None:
    runtime = make_runtime(max_transcript_chars=3)

    result = asyncio.run(runtime.push_to_talk(text_hint="1234"))

    assert result.success is False
    assert result.metadata["error_category"] == "VoiceRuntimeError"


def test_voice_runtime_disabled_blocks_start() -> None:
    runtime = make_runtime(enabled=False)

    with pytest.raises(Exception):
        asyncio.run(runtime.start_session())


def test_voice_runtime_error_recovers_on_start() -> None:
    runtime = make_runtime()
    failed = asyncio.run(runtime.push_to_talk(text_hint=""))

    recovered = asyncio.run(runtime.start_session())

    assert failed.state == "error"
    assert recovered.state == "idle"
