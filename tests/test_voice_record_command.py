import asyncio

import jsonlines

from nova_core.voice import DummyMicrophoneRecorder
from tests.test_agent_runtime import make_runtime, make_task


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def enable_recording(runtime, tmp_path, *, delete_temp=True):
    runtime.context.settings.voice.recording_enabled = True
    runtime.context.settings.voice.recording_dir = tmp_path / "recordings"
    runtime.context.settings.voice.max_record_seconds = 5
    runtime.context.settings.voice.delete_temp_recordings = delete_temp
    runtime.context.microphone_recorder = DummyMicrophoneRecorder()


def test_recording_disabled_denies_command(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    runtime.context.microphone_recorder = DummyMicrophoneRecorder()

    result = asyncio.run(runtime.dispatch(make_task("/voice record 1", session)))

    assert result.success is False
    assert result.output_text == "Voice recording failed safely."


def test_duration_over_max_rejected(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/voice record 6", session)))

    assert result.success is False
    assert result.error == "VoiceProviderError"


def test_duration_less_or_equal_zero_rejected(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/voice record 0", session)))

    assert result.success is False
    assert result.error == "VoiceProviderError"


def test_recording_command_calls_stt_flow(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/voice record 1", session)))

    records = read_jsonl(settings.audit.log_path)
    assert result.success is True
    assert any(record["action"] == "voice_recording_completed" for record in records)
    assert any(record["action"] == "voice_pipeline_completed" for record in records)


def test_temporary_file_deleted_when_enabled(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path, delete_temp=True)

    result = asyncio.run(runtime.dispatch(make_task("/voice record 1", session)))

    assert result.success is True
    assert list((tmp_path / "recordings").glob("*.wav")) == []


def test_temporary_file_kept_when_disabled(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path, delete_temp=False)

    result = asyncio.run(runtime.dispatch(make_task("/voice record 1", session)))

    assert result.success is True
    assert len(list((tmp_path / "recordings").glob("*.wav"))) == 1


def test_recording_audit_does_not_store_full_path_or_raw_audio(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path, delete_temp=False)

    asyncio.run(runtime.dispatch(make_task("/voice record 1", session)))

    records = read_jsonl(settings.audit.log_path)
    serialized = str(records)
    assert str(tmp_path / "recordings") not in serialized
    assert "nova_recording_" not in serialized
    assert "\\x00\\x00" not in serialized
    assert any(record["action"] == "voice_recording_completed" for record in records)


def test_no_recording_starts_without_explicit_command(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)
    enable_recording(runtime, tmp_path)

    asyncio.run(runtime.dispatch(make_task("/voice say hello", session)))

    records = read_jsonl(settings.audit.log_path)
    assert not any(record["action"] == "voice_recording_started" for record in records)
