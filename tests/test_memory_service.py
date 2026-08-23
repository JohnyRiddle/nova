import jsonlines
import pytest

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings
from nova_core.events import EventBus, EventType
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.memory import (
    MemoryGovernance,
    MemoryGovernanceError,
    MemoryItem,
    MemoryPermissionError,
    MemoryPolicy,
    MemorySensitivity,
    MemoryService,
    MemoryStore,
    MemoryType,
)
from nova_core.permissions import PermissionDecision, PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


class DenyPermissionEngine(PermissionEngine):
    def check(self, **kwargs):
        return PermissionDecision.DENY

    def evaluate(self, **kwargs):
        result = super().evaluate(**kwargs)
        return result.model_copy(update={"decision": PermissionDecision.DENY, "reason": "test deny"})


def make_service(tmp_path, *, confirmation=True, permission_engine=None, enabled=True):
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    service = MemoryService(
        store=MemoryStore(tmp_path / "memory.json"),
        policy=MemoryPolicy(),
        governance=MemoryGovernance(max_item_length=50),
        permission_engine=permission_engine or PermissionEngine(audit_logger),
        audit_logger=audit_logger,
        event_bus=event_bus,
        confirmation_provider=StaticConfirmationProvider(approved=confirmation),
        enabled=enabled,
    )
    return service, session, settings, event_bus


def test_remember_recall_forget_write_audit(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path)

    item = service.remember("Я работаю над проектом NOVA", session, tags=["nova"])
    recalled = service.recall(session, query="NOVA")
    deleted = service.forget(session, item.memory_id)

    records = read_jsonl(settings.audit.log_path)
    assert recalled == [item]
    assert deleted is True
    assert any(record["action"] == "memory_written" for record in records)
    assert any(record["action"] == "memory_read_completed" for record in records)
    assert any(record["action"] == "memory_deleted" for record in records)


def test_memory_write_passes_permission_and_confirmation(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path, confirmation=True)

    service.remember("remember me", session)

    records = read_jsonl(settings.audit.log_path)
    assert any(record["action"] == "memory.write" for record in records)
    assert any(record["details"].get("confirmation") == "approved" for record in records)


def test_memory_delete_denied_when_confirmation_denies(tmp_path) -> None:
    service, session, _, _ = make_service(tmp_path, confirmation=True)
    item = service.remember("remember me", session)
    service.confirmation_provider = StaticConfirmationProvider(approved=False)

    with pytest.raises(MemoryPermissionError):
        service.forget(session, item.memory_id)


def test_memory_permission_denied(tmp_path) -> None:
    service, session, _, _ = make_service(
        tmp_path,
        permission_engine=DenyPermissionEngine(),
    )

    with pytest.raises(MemoryPermissionError):
        service.remember("remember me", session)


def test_audit_does_not_contain_full_content(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path)

    service.remember("секретный текст памяти", session)

    records = read_jsonl(settings.audit.log_path)
    assert "секретный текст памяти" not in str(records)
    assert any(record["details"].get("content_length") == len("секретный текст памяти") for record in records)


def test_governance_errors_are_safe_and_audited(tmp_path) -> None:
    service, session, settings, _ = make_service(tmp_path)

    with pytest.raises(MemoryGovernanceError):
        service.remember("", session)

    records = read_jsonl(settings.audit.log_path)
    assert records[-1]["action"] == "memory_write_failed"


def test_memory_events_are_published(tmp_path) -> None:
    service, session, _, event_bus = make_service(tmp_path)
    seen: list[str] = []
    event_bus.subscribe("*", lambda event: seen.append(str(event.event_type)))

    item = service.remember("hello", session)
    service.recall(session)
    service.forget(session, item.memory_id)

    assert str(EventType.MEMORY_WRITE_REQUESTED) in seen
    assert str(EventType.MEMORY_WRITTEN) in seen
    assert str(EventType.MEMORY_READ_COMPLETED) in seen
    assert str(EventType.MEMORY_DELETED) in seen


def test_recall_can_filter_type_and_tag(tmp_path) -> None:
    service, session, _, _ = make_service(tmp_path)
    service.remember("note", session, type=MemoryType.NOTE, tags=["a"])
    service.remember("task", session, type=MemoryType.TASK, tags=["b"])

    assert [item.content for item in service.recall(session, type=MemoryType.TASK)] == ["task"]
    assert [item.content for item in service.recall(session, tag="a")] == ["note"]


def test_memory_disabled_rejects_actions(tmp_path) -> None:
    service, session, _, _ = make_service(tmp_path, enabled=False)

    with pytest.raises(MemoryPermissionError):
        service.recall(session)


def test_memory_service_remember_creates_memory_item_without_session(tmp_path) -> None:
    service = MemoryService(store=MemoryStore(tmp_path / "memory.json"), policy=MemoryPolicy())

    item = service.remember("hello", memory_type="project", tags=["nova"], metadata={"x": 1})

    assert isinstance(item, MemoryItem)
    assert item.memory_type == "project"
    assert item.metadata == {"x": 1}


def test_memory_service_recall_returns_matching_items_without_session(tmp_path) -> None:
    service = MemoryService(store=MemoryStore(tmp_path / "memory.json"), policy=MemoryPolicy())
    service.remember("NOVA project memory", memory_type="project", tags=["nova"])
    service.remember("other")

    results = service.recall("NOVA", memory_types=["project"], tags=["nova"])

    assert [item.content for item in results] == ["NOVA project memory"]


def test_memory_service_enforces_policy(tmp_path) -> None:
    class DenyWritePolicy(MemoryPolicy):
        def can_write(self, memory_item, identity=None, context=None):
            return False

    service = MemoryService(store=MemoryStore(tmp_path / "memory.json"), policy=DenyWritePolicy())

    with pytest.raises(MemoryPermissionError):
        service.remember("blocked")


def test_memory_service_audits_writes_and_reads_if_logger_exists(tmp_path) -> None:
    class FakeAuditLogger:
        def __init__(self):
            self.records = []

        def log(self, record):
            self.records.append(record)

    logger = FakeAuditLogger()
    service = MemoryService(store=MemoryStore(tmp_path / "memory.json"), policy=MemoryPolicy(), audit_logger=logger)

    service.remember("hello")
    service.recall("hello")

    assert "memory_written" in [record.action for record in logger.records]
    assert "memory_read_completed" in [record.action for record in logger.records]


def test_can_use_for_cloud_returns_false_for_private_sensitive_memory(tmp_path) -> None:
    service = MemoryService(store=MemoryStore(tmp_path / "memory.json"), policy=MemoryPolicy())
    private = service.remember("private", privacy_level="private")
    sensitive = service.remember("sensitive", privacy_level="sensitive")

    assert service.can_use_for_cloud(private.id) is False
    assert service.can_use_for_cloud(sensitive.id) is False
