import jsonlines

from nova_core.audit import AuditLogger
from nova_core.events import EventBus, EventType
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.voice import DummySTTProvider, DummyTTSProvider, VoiceProviderError, VoiceState


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def test_voice_state_starts_disabled_by_default() -> None:
    state = VoiceState()

    assert state.enabled is False
    assert state.wake_word_enabled is False
    assert state.input_mode == "manual"
    assert state.output_enabled is True


def test_voice_state_toggle_changes_state_and_records_events(tmp_path) -> None:
    event_bus = EventBus()
    seen: list[str] = []
    event_bus.subscribe("*", lambda event: seen.append(str(event.event_type)))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(tmp_path / "audit.jsonl")
    state = VoiceState(event_bus=event_bus, audit_logger=audit_logger, session=session)

    assert state.toggle() is True
    assert state.toggle() is False

    records = read_jsonl(tmp_path / "audit.jsonl")
    assert [record["action"] for record in records] == ["voice_enabled", "voice_disabled"]
    assert seen == [str(EventType.VOICE_ENABLED), str(EventType.VOICE_DISABLED)]


def test_dummy_stt_returns_text_input() -> None:
    import asyncio

    provider = DummySTTProvider()

    assert asyncio.run(provider.transcribe("привет")) == "привет"


def test_dummy_stt_rejects_empty_input() -> None:
    import asyncio
    import pytest

    provider = DummySTTProvider()

    with pytest.raises(VoiceProviderError):
        asyncio.run(provider.transcribe(""))


def test_dummy_tts_stores_last_spoken_text() -> None:
    import asyncio

    provider = DummyTTSProvider()

    asyncio.run(provider.speak("ответ"))

    assert provider.last_spoken_text == "ответ"
