import jsonlines

from nova_core.audit import AuditLogger
from nova_core.permissions import (
    ActorKind,
    Capability,
    CapabilityRegistry,
    ConfirmationFlow,
    PermissionDecision,
    PermissionEngine,
    StaticConfirmationProvider,
)
from nova_core.security import RiskClassifier, RiskLevel, TrustLevel


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def test_capability_registry_defines_known_capabilities() -> None:
    registry = CapabilityRegistry()

    assert registry.contains(Capability.SYSTEM_OPEN_APP)
    assert registry.risk_for(Capability.VOICE_LISTEN) == RiskLevel.MEDIUM
    assert registry.risk_for(Capability.VOICE_TRANSCRIBE) == RiskLevel.MEDIUM
    assert registry.risk_for(Capability.VOICE_SPEAK) == RiskLevel.LOW
    assert registry.risk_for(Capability.VOICE_TOGGLE) == RiskLevel.LOW
    assert registry.contains(Capability.LLM_LOCAL_GENERATE)
    assert registry.risk_for(Capability.LLM_LOCAL_GENERATE) == RiskLevel.LOW
    assert registry.risk_for(Capability.LLM_CLOUD_GENERATE) == RiskLevel.MEDIUM
    assert registry.risk_for(Capability.SYSTEM_DELETE_FILE) == RiskLevel.CRITICAL
    assert registry.get(Capability.MEMORY_READ).private_memory is True


def test_permission_engine_allows_low_risk_declared_capability() -> None:
    engine = PermissionEngine()

    result = engine.evaluate(
        actor_id="agent:system",
        trust_level=TrustLevel.TRUSTED,
        capability=Capability.SYSTEM_OPEN_APP,
        agent_capabilities={Capability.SYSTEM_OPEN_APP},
    )

    assert result.decision == PermissionDecision.ALLOW
    assert result.risk.level == RiskLevel.MEDIUM


def test_permission_engine_denies_unknown_capability(tmp_path) -> None:
    audit_path = tmp_path / "audit.jsonl"
    engine = PermissionEngine(AuditLogger(audit_path))

    decision = engine.check(
        actor_id="agent:test",
        trust_level=TrustLevel.TRUSTED,
        capability="system.unknown",
    )

    assert decision == PermissionDecision.DENY
    assert read_jsonl(audit_path)[0]["decision"] == PermissionDecision.DENY


def test_permission_engine_denies_undeclared_agent_capability() -> None:
    engine = PermissionEngine()

    result = engine.evaluate(
        actor_id="agent:limited",
        trust_level=TrustLevel.TRUSTED,
        capability=Capability.SYSTEM_OPEN_APP,
        agent_capabilities={Capability.VOICE_SPEAK},
    )

    assert result.decision == PermissionDecision.DENY
    assert result.reason == "Agent did not declare the requested capability."


def test_permission_engine_denies_blocked_identity() -> None:
    engine = PermissionEngine()

    decision = engine.check(
        actor_id="device:blocked",
        trust_level=TrustLevel.BLOCKED,
        capability=Capability.SYSTEM_OPEN_APP,
    )

    assert decision == PermissionDecision.DENY


def test_permission_engine_requires_confirmation_for_high_risk() -> None:
    engine = PermissionEngine()

    decision = engine.check(
        actor_id="agent:test",
        trust_level=TrustLevel.TRUSTED,
        capability=Capability.SYSTEM_RUN_COMMAND,
        risk_level=RiskLevel.HIGH,
    )

    assert decision == PermissionDecision.REQUIRE_CONFIRMATION


def test_permission_engine_requires_confirmation_for_critical_even_with_override() -> None:
    engine = PermissionEngine(
        risk_classifier=RiskClassifier({Capability.SYSTEM_DELETE_FILE: RiskLevel.CRITICAL})
    )

    result = engine.evaluate(
        actor_id="agent:test",
        trust_level=TrustLevel.ROOT,
        capability=Capability.SYSTEM_DELETE_FILE,
        risk_level=RiskLevel.LOW,
    )

    assert result.decision == PermissionDecision.REQUIRE_CONFIRMATION
    assert result.risk.level == RiskLevel.CRITICAL


def test_external_service_cannot_access_private_memory() -> None:
    engine = PermissionEngine()

    result = engine.evaluate(
        actor_id="service:cloud",
        actor_kind=ActorKind.SERVICE,
        trust_level=TrustLevel.EXTERNAL,
        capability=Capability.MEMORY_READ,
    )

    assert result.decision == PermissionDecision.DENY
    assert result.reason == "External services cannot access private memory."


def test_permission_checks_are_audited(tmp_path) -> None:
    audit_path = tmp_path / "audit.jsonl"
    engine = PermissionEngine(AuditLogger(audit_path))

    result = engine.evaluate(
        actor_id="agent:system",
        trust_level=TrustLevel.TRUSTED,
        capability=Capability.SYSTEM_OPEN_APP,
        target="browser",
    )

    records = read_jsonl(audit_path)

    assert result.decision == PermissionDecision.ALLOW
    assert records[0]["action"] == Capability.SYSTEM_OPEN_APP
    assert records[0]["decision"] == PermissionDecision.ALLOW
    assert records[0]["details"]["target"] == "browser"


def test_confirmation_flow_audits_approval_and_denial(tmp_path) -> None:
    audit_path = tmp_path / "audit.jsonl"
    audit_logger = AuditLogger(audit_path)
    engine = PermissionEngine(audit_logger)
    result = engine.evaluate(
        actor_id="agent:system",
        trust_level=TrustLevel.TRUSTED,
        capability=Capability.SYSTEM_RUN_COMMAND,
        target="allowlisted-command",
    )

    approved = ConfirmationFlow(
        StaticConfirmationProvider(approved=True),
        audit_logger,
    ).resolve(result)
    denied = ConfirmationFlow(
        StaticConfirmationProvider(approved=False),
        audit_logger,
    ).resolve(result)

    records = read_jsonl(audit_path)

    assert approved == PermissionDecision.ALLOW
    assert denied == PermissionDecision.DENY
    assert [record["decision"] for record in records] == [
        PermissionDecision.REQUIRE_CONFIRMATION,
        PermissionDecision.ALLOW,
        PermissionDecision.DENY,
    ]
