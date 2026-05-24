import asyncio

import jsonlines

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.security import RiskLevel


def test_audit_logger_writes_jsonl(tmp_path) -> None:
    path = tmp_path / "audit" / "audit.jsonl"
    logger = AuditLogger(path)

    logger.log(
        AuditRecord(
            action="identity.created",
            actor_id="test",
            risk_level=RiskLevel.LOW,
            decision=AuditDecision.CREATED,
            details={"device": "local"},
        )
    )

    with jsonlines.open(path) as reader:
        records = list(reader)

    assert len(records) == 1
    assert records[0]["action"] == "identity.created"
    assert records[0]["actor_id"] == "test"
    assert records[0]["risk_level"] == RiskLevel.LOW
    assert records[0]["decision"] == AuditDecision.CREATED
    assert records[0]["details"] == {"device": "local"}


def test_audit_logger_async_log(tmp_path) -> None:
    path = tmp_path / "audit.jsonl"
    logger = AuditLogger(path)

    asyncio.run(logger.alog(AuditRecord(action="session.started", actor_id="test")))

    with jsonlines.open(path) as reader:
        records = list(reader)

    assert records[0]["action"] == "session.started"


def test_audit_logger_records_permission_checks(tmp_path) -> None:
    path = tmp_path / "permission.jsonl"
    logger = AuditLogger(path)

    logger.log_permission_check(
        actor_id="agent:test",
        action="system.run_command",
        decision=AuditDecision.DENY,
        risk_level=RiskLevel.HIGH,
        details={"reason": "Phase 0 default deny"},
    )

    with jsonlines.open(path) as reader:
        records = list(reader)

    assert records[0]["action"] == "system.run_command"
    assert records[0]["decision"] == AuditDecision.DENY
    assert records[0]["risk_level"] == RiskLevel.HIGH
