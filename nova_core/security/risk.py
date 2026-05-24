"""Risk classification for actions and events."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RiskAssessment(BaseModel):
    level: RiskLevel = RiskLevel.LOW
    reason: str = "No elevated risk detected."


class RiskClassifier:
    """Resolve action risk from capability and optional policy overrides."""

    def __init__(self, overrides: dict[str, RiskLevel] | None = None) -> None:
        self.overrides = overrides or {}

    def classify(self, capability: str, default: RiskLevel) -> RiskAssessment:
        if capability in self.overrides:
            return RiskAssessment(
                level=self.overrides[capability],
                reason="Risk level overridden by policy.",
            )

        return RiskAssessment(
            level=default,
            reason="Risk level resolved from capability registry.",
        )
