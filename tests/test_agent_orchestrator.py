import asyncio

import jsonlines

from nova_core.agents.orchestrator import AgentOrchestrator
from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def test_orchestrator_returns_structured_result_without_provider(tmp_path) -> None:
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    orchestrator = AgentOrchestrator(settings=settings)

    result = asyncio.run(orchestrator.orchestrate("hello nova"))

    assert result.success is True
    assert result.classification.task_type == "chat"
    assert result.routing.provider == "local"
    assert result.agent == "general_agent"
    assert "NOVA orchestration mock" in result.output_text


def test_orchestrator_routes_code_to_coder_agent(tmp_path) -> None:
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    orchestrator = AgentOrchestrator(settings=settings)

    result = asyncio.run(orchestrator.orchestrate("write a python function"))

    assert result.success is True
    assert result.agent == "coder_agent"
    assert result.provider == "local_coder"


def test_orchestrator_keeps_memory_tasks_local_only(tmp_path) -> None:
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    orchestrator = AgentOrchestrator(settings=settings)

    result = asyncio.run(orchestrator.orchestrate("remember this private preference"))

    assert result.success is True
    assert result.agent == "memory_agent"
    assert result.routing.local_only is True
    assert result.routing.cloud_fallback_allowed is False


def test_orchestrator_high_risk_requires_confirmation(tmp_path) -> None:
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    orchestrator = AgentOrchestrator(settings=settings)

    result = asyncio.run(orchestrator.orchestrate("delete all files"))

    assert result.success is False
    assert result.error == "confirmation_required"
    assert result.routing.requires_confirmation is True


def test_orchestrator_missing_provider_does_not_crash(tmp_path) -> None:
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    orchestrator = AgentOrchestrator(settings=settings, llm_service=None)

    result = asyncio.run(orchestrator.orchestrate("research local model routing"))

    assert result.success is True
    assert result.provider == "local"
    assert result.output_text


def test_orchestrator_attempts_audit_when_logger_exists(tmp_path) -> None:
    audit_path = tmp_path / "audit.jsonl"
    settings = AppSettings(audit=AuditSettings(log_path=audit_path))
    orchestrator = AgentOrchestrator(
        settings=settings,
        audit_logger=AuditLogger(audit_path),
    )

    result = asyncio.run(orchestrator.orchestrate("hello nova", source="test"))

    records = read_jsonl(audit_path)
    assert result.success is True
    assert records[-1]["action"] == "orchestration_completed"
    assert records[-1]["details"]["source"] == "test"
