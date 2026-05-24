import asyncio

import jsonlines

from tests.test_agent_runtime import make_runtime, make_task


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def test_voice_stt_rejects_missing_file(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    missing = tmp_path / "missing.wav"

    result = asyncio.run(runtime.dispatch(make_task(f"/voice stt {missing}", session)))

    assert result.success is False
    assert result.error == "VoiceProviderError"
    assert result.output_text == "Voice STT failed safely."


def test_voice_stt_rejects_unsupported_extension(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    audio = tmp_path / "speech.txt"
    audio.write_text("hello", encoding="utf-8")

    result = asyncio.run(runtime.dispatch(make_task(f"/voice stt {audio}", session)))

    assert result.success is False
    assert result.error == "VoiceProviderError"


def test_voice_say_calls_tts_provider(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    tts = runtime.context.voice_pipeline.tts_provider

    result = asyncio.run(runtime.dispatch(make_task("/voice say hello from nova", session)))

    assert result.success is True
    assert result.output_text == "Voice output completed."
    assert tts.last_spoken_text == "hello from nova"


def test_voice_stt_audit_does_not_store_full_path(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)
    missing = tmp_path / "secret-folder" / "private-speech.wav"

    asyncio.run(runtime.dispatch(make_task(f"/voice stt {missing}", session)))

    records = read_jsonl(settings.audit.log_path)
    serialized = str(records)
    assert str(missing) not in serialized
    assert "private-speech.wav" not in serialized
    assert any(record["action"] == "voice_stt_failed" for record in records)


def test_voice_say_audit_does_not_store_full_text(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)

    asyncio.run(runtime.dispatch(make_task("/voice say secret spoken phrase", session)))

    records = read_jsonl(settings.audit.log_path)
    serialized = str(records)
    assert "secret spoken phrase" not in serialized
    assert any(record["action"] == "voice_tts_completed" for record in records)
