"""Confirmation flow for permission decisions."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel

from nova_core.audit import AuditDecision, AuditLogger
from nova_core.permissions.permission_engine import PermissionDecision, PermissionResult


class ConfirmationPrompt(BaseModel):
    action: str
    target: str | None = None
    risk: str
    reason: str


class ConfirmationProvider(Protocol):
    def confirm(self, prompt: ConfirmationPrompt) -> bool:
        ...


class StaticConfirmationProvider:
    """Deterministic confirmation provider for tests and non-interactive flows."""

    def __init__(self, approved: bool) -> None:
        self.approved = approved

    def confirm(self, prompt: ConfirmationPrompt) -> bool:
        return self.approved


class CLIConfirmationProvider:
    """Simple CLI confirmation provider for future local command flows."""

    def confirm(self, prompt: ConfirmationPrompt) -> bool:
        print("NOVA wants to execute:")
        print(f"Action: {prompt.action}")
        if prompt.target:
            print(f"Target: {prompt.target}")
        print(f"Risk: {prompt.risk}")
        print(f"Reason: {prompt.reason}")
        answer = input("Confirm? yes/no: ").strip().lower()
        return answer in {"y", "yes"}


class ConfirmationFlow:
    def __init__(
        self,
        provider: ConfirmationProvider,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self.provider = provider
        self.audit_logger = audit_logger

    def resolve(self, result: PermissionResult) -> PermissionDecision:
        if result.decision is not PermissionDecision.REQUIRE_CONFIRMATION:
            return result.decision

        prompt = ConfirmationPrompt(
            action=result.request.capability,
            target=result.request.target,
            risk=result.risk.level,
            reason=result.reason,
        )
        approved = self.provider.confirm(prompt)
        decision = PermissionDecision.ALLOW if approved else PermissionDecision.DENY

        if self.audit_logger is not None:
            self.audit_logger.log_permission_check(
                actor_id=result.request.actor_id,
                action=result.request.capability,
                decision=AuditDecision(decision.value),
                risk_level=result.risk.level,
                details={
                    "target": result.request.target,
                    "confirmation": "approved" if approved else "denied",
                },
            )

        return decision


def deny_by_default() -> PermissionDecision:
    return PermissionDecision.DENY
