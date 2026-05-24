import asyncio

import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings
from nova_core.events import EventBus, EventType
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.permissions import PermissionDecision, PermissionEngine
from nova_core.voice import (
    DummySTTProvider,
    DummyTTSProvider,
    SAFE_VOICE_ERROR_MESSAGE,
    VoicePipeline,
    VoiceState,
)


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


class DenyPermissionEngine(PermissionEngine):
    def check(self, **kwargs):
        return PermissionDecision.DENY


def make_pipeline(tmp_path, *, enabled: bool = True, permission_engine=None):
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    permission_engine = permission_engine or PermissionEngine(audit_logger)
    llm_service = LLMService(
        settings=settings,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    tts = DummyTTSProvider()
    state = VoiceState(
        enabled=enabled,
        wake_word_enabled=False,
        input_mode="manual",
        output_enabled=True,
        event_bus=event_bus,
        audit_logger=audit_logger,
        session=session,
    )
    pipeline = VoicePipeline(
        state=state,
        stt_provider=DummySTTProvider(),
        tts_provider=tts,
        llm_service=llm_service,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    return pipeline, session, settings, event_bus, tts


def test_pipeline_rejects_input_when_voice_disabled(tmp_path) -> None:
    pipeline, session, settings, _, _ = make_pipeline(tmp_path, enabled=False)

    response = asyncio.run(pipeline.process_input("привет", session))

    records = read_jsonl(settings.audit.log_path)
    assert response == SAFE_VOICE_ERROR_MESSAGE
    assert records[-1]["action"] == "voice_pipeline_failed"


def test_pipeline_processes_manual_text_when_enabled(tmp_path) -> None:
    pipeline, session, settings, _, tts = make_pipeline(tmp_path, enabled=True)

    response = asyncio.run(pipeline.process_input("привет", session))

    records = read_jsonl(settings.audit.log_path)
    assert response == "NOVA mock response: привет"
    assert tts.last_spoken_text == response
    assert any(record["action"] == "voice_pipeline_completed" for record in records)


def test_permission_denied_produces_safe_error(tmp_path) -> None:
    pipeline, session, settings, _, _ = make_pipeline(
        tmp_path,
        enabled=True,
        permission_engine=DenyPermissionEngine(),
    )

    response = asyncio.run(pipeline.process_input("привет", session))

    records = read_jsonl(settings.audit.log_path)
    assert response == SAFE_VOICE_ERROR_MESSAGE
    assert records[-1]["action"] == "voice_pipeline_failed"


def test_pipeline_audit_does_not_store_transcript_body(tmp_path) -> None:
    pipeline, session, settings, _, _ = make_pipeline(tmp_path, enabled=True)

    asyncio.run(pipeline.process_input("секретная фраза", session))

    records = read_jsonl(settings.audit.log_path)
    assert "секретная фраза" not in str(records)
    assert any(
        record["details"].get("transcript_length") == len("секретная фраза")
        for record in records
    )


def test_pipeline_publishes_voice_events(tmp_path) -> None:
    pipeline, session, _, event_bus, _ = make_pipeline(tmp_path, enabled=True)
    seen: list[str] = []
    event_bus.subscribe("*", lambda event: seen.append(str(event.event_type)))

    asyncio.run(pipeline.process_input("привет", session))

    assert str(EventType.VOICE_PIPELINE_STARTED) in seen
    assert str(EventType.VOICE_TRANSCRIPTION_COMPLETED) in seen
    assert str(EventType.VOICE_TTS_COMPLETED) in seen
    assert str(EventType.VOICE_PIPELINE_COMPLETED) in seen
