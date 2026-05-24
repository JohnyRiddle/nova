"""Permission engine for capability checks."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from nova_core.audit import AuditDecision, AuditLogger
from nova_core.permissions.capabilities import Capability, CapabilityRegistry
from nova_core.security.risk import RiskAssessment, RiskClassifier, RiskLevel
from nova_core.security.trust_levels import TrustLevel


class PermissionDecision(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_CONFIRMATION = "REQUIRE_CONFIRMATION"


class ActorKind(StrEnum):
    USER = "user"
    AGENT = "agent"
    DEVICE = "device"
    SERVICE = "service"


class PermissionRequest(BaseModel):
    actor_id: str
    trust_level: TrustLevel
    capability: str
    actor_kind: ActorKind = ActorKind.AGENT
    target: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    agent_capabilities: set[str] | None = None


class PermissionResult(BaseModel):
    request: PermissionRequest
    decision: PermissionDecision
    risk: RiskAssessment
    reason: str


class PermissionEngine:
    def __init__(
        self,
        audit_logger: AuditLogger | None = None,
        registry: CapabilityRegistry | None = None,
        risk_classifier: RiskClassifier | None = None,
    ) -> None:
        self.audit_logger = audit_logger
        self.registry = registry or CapabilityRegistry()
        self.risk_classifier = risk_classifier or RiskClassifier()

    def check(
        self,
        *,
        actor_id: str,
        trust_level: TrustLevel,
        capability: Capability | str,
        risk_level: RiskLevel | None = None,
        actor_kind: ActorKind | str = ActorKind.AGENT,
        target: str | None = None,
        context: dict[str, Any] | None = None,
        agent_capabilities: Iterable[Capability | str] | None = None,
    ) -> PermissionDecision:
        return self.evaluate(
            actor_id=actor_id,
            trust_level=trust_level,
            capability=capability,
            risk_level=risk_level,
            actor_kind=actor_kind,
            target=target,
            context=context,
            agent_capabilities=agent_capabilities,
        ).decision

    def evaluate(
        self,
        *,
        actor_id: str,
        trust_level: TrustLevel,
        capability: Capability | str,
        risk_level: RiskLevel | None = None,
        actor_kind: ActorKind | str = ActorKind.AGENT,
        target: str | None = None,
        context: dict[str, Any] | None = None,
        agent_capabilities: Iterable[Capability | str] | None = None,
    ) -> PermissionResult:
        capability_name = str(capability)
        request = PermissionRequest(
            actor_id=actor_id,
            trust_level=trust_level,
            capability=capability_name,
            actor_kind=ActorKind(str(actor_kind)),
            target=target,
            context=context or {},
            agent_capabilities=self._normalize_capabilities(agent_capabilities),
        )
        result = self._evaluate_request(request, risk_level)
        self._audit(result)
        return result

    def _evaluate_request(
        self,
        request: PermissionRequest,
        risk_level: RiskLevel | None,
    ) -> PermissionResult:
        definition = self.registry.get(request.capability)
        if definition is None:
            return PermissionResult(
                request=request,
                decision=PermissionDecision.DENY,
                risk=RiskAssessment(level=RiskLevel.LOW, reason="Unknown capability."),
                reason="Unknown capability is denied by default.",
            )

        risk = self.risk_classifier.classify(
            request.capability,
            self._effective_requested_risk(definition.risk_level, risk_level),
        )
        if definition.risk_level is RiskLevel.CRITICAL:
            risk = RiskAssessment(
                level=RiskLevel.CRITICAL,
                reason="Critical capability always keeps critical risk.",
            )

        if request.trust_level is TrustLevel.BLOCKED:
            return PermissionResult(
                request=request,
                decision=PermissionDecision.DENY,
                risk=risk,
                reason="Blocked identities cannot execute commands.",
            )

        if (
            request.agent_capabilities is not None
            and request.capability not in request.agent_capabilities
        ):
            return PermissionResult(
                request=request,
                decision=PermissionDecision.DENY,
                risk=risk,
                reason="Agent did not declare the requested capability.",
            )

        if definition.private_memory and request.actor_kind is ActorKind.SERVICE:
            return PermissionResult(
                request=request,
                decision=PermissionDecision.DENY,
                risk=risk,
                reason="External services cannot access private memory.",
            )

        if risk.level in {RiskLevel.HIGH, RiskLevel.CRITICAL}:
            return PermissionResult(
                request=request,
                decision=PermissionDecision.REQUIRE_CONFIRMATION,
                risk=risk,
                reason="High and critical risk actions require confirmation.",
            )

        return PermissionResult(
            request=request,
            decision=PermissionDecision.ALLOW,
            risk=risk,
            reason="Capability allowed by current policy.",
        )

    def _audit(self, result: PermissionResult) -> None:
        if self.audit_logger is None:
            return

        self.audit_logger.log_permission_check(
            actor_id=result.request.actor_id,
            action=result.request.capability,
            decision=AuditDecision(result.decision.value),
            risk_level=result.risk.level,
            details={
                "actor_kind": result.request.actor_kind,
                "trust_level": result.request.trust_level.name,
                "target": result.request.target,
                "reason": result.reason,
                "risk_reason": result.risk.reason,
                "context": result.request.context,
            },
        )

    def _normalize_capabilities(
        self,
        capabilities: Iterable[Capability | str] | None,
    ) -> set[str] | None:
        if capabilities is None:
            return None
        return {str(capability) for capability in capabilities}

    def _effective_requested_risk(
        self,
        registry_risk: RiskLevel,
        requested_risk: RiskLevel | None,
    ) -> RiskLevel:
        if requested_risk is None:
            return registry_risk

        order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }
        return requested_risk if order[requested_risk] > order[registry_risk] else registry_risk
