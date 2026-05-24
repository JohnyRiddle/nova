import asyncio

import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, LLMSettings
from nova_core.events import EventBus, EventType
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.llm.service import SAFE_LLM_ERROR_MESSAGE
from nova_core.permissions import PermissionEngine


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_service(tmp_path, settings: AppSettings | None = None):
    settings = settings or AppSettings(
        llm=LLMSettings(provider="dummy"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    service = LLMService(
        settings=settings,
        permission_engine=PermissionEngine(audit_logger),
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    return service, session, settings, event_bus


def test_llm_service_uses_dummy_provider_by_default(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path)

    response = asyncio.run(service.generate_response("hello", session))

    assert settings.llm.provider == "dummy"
    assert response == "NOVA mock response: hello"


def test_cloud_provider_denied_when_allow_cloud_false(tmp_path) -> None:
    settings = AppSettings(
        llm=LLMSettings(provider="openai", allow_cloud=False),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    service, session, _, _ = make_service(tmp_path, settings)

    response = asyncio.run(service.generate_response("hello", session))

    assert response == SAFE_LLM_ERROR_MESSAGE
    records = read_jsonl(settings.audit.log_path)
    assert records[-1]["action"] == "llm_request_failed"


def test_cloud_provider_runs_permission_check_when_enabled_without_key(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("NOVA_TEST_OPENAI_KEY", raising=False)
    settings = AppSettings(
        llm=LLMSettings(provider="openai", allow_cloud=True),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    settings.openai.api_key_env = "NOVA_TEST_OPENAI_KEY"
    service, session, _, _ = make_service(tmp_path, settings)

    response = asyncio.run(service.generate_response("hello", session))

    records = read_jsonl(settings.audit.log_path)
    assert response == SAFE_LLM_ERROR_MESSAGE
    assert any(record["action"] == "llm.cloud.generate" for record in records)
    assert records[-1]["action"] == "llm_request_failed"


def test_audit_event_is_created_on_success_without_prompt_body(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path)

    asyncio.run(service.generate_response("secret prompt body", session))

    records = read_jsonl(settings.audit.log_path)
    completed = [record for record in records if record["action"] == "llm_request_completed"][0]

    assert completed["details"]["provider"] == "dummy"
    assert completed["details"]["prompt_length"] == len("secret prompt body")
    assert "secret prompt body" not in str(records)


def test_audit_event_is_created_on_failure_without_prompt_body(tmp_path) -> None:
    settings = AppSettings(
        llm=LLMSettings(provider="missing"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    service, session, _, _ = make_service(tmp_path, settings)

    response = asyncio.run(service.generate_response("do not log me", session))

    records = read_jsonl(settings.audit.log_path)
    assert response == SAFE_LLM_ERROR_MESSAGE
    assert records[-1]["action"] == "llm_request_failed"
    assert "do not log me" not in str(records)


def test_unknown_provider_returns_safe_error(tmp_path) -> None:
    settings = AppSettings(
        llm=LLMSettings(provider="unknown"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    service, session, _, _ = make_service(tmp_path, settings)

    response = asyncio.run(service.generate_response("hello", session))

    assert response == SAFE_LLM_ERROR_MESSAGE


def test_llm_service_publishes_success_events(tmp_path) -> None:
    service, session, _, event_bus = make_service(tmp_path)
    seen: list[str] = []

    event_bus.subscribe("*", lambda event: seen.append(str(event.event_type)))
    asyncio.run(service.generate_response("hello", session))

    assert str(EventType.LLM_REQUEST_STARTED) in seen
    assert str(EventType.LLM_RESPONSE_RECEIVED) in seen


def test_llm_service_publishes_failure_events(tmp_path) -> None:
    settings = AppSettings(
        llm=LLMSettings(provider="unknown"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    service, session, _, event_bus = make_service(tmp_path, settings)
    seen: list[str] = []

    event_bus.subscribe("*", lambda event: seen.append(str(event.event_type)))
    asyncio.run(service.generate_response("hello", session))

    assert str(EventType.LLM_REQUEST_STARTED) in seen
    assert str(EventType.LLM_REQUEST_FAILED) in seen
