"""Audit log records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from enum import StrEnum

from nova_core.security.risk import RiskLevel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuditDecision(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_CONFIRMATION = "REQUIRE_CONFIRMATION"
    EXECUTED = "EXECUTED"
    CREATED = "CREATED"


class AuditRecord(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=utc_now)
    session_id: UUID | None = None
    actor_id: UUID | str
    device_id: UUID | None = None
    agent_id: UUID | None = None
    action: str
    risk_level: RiskLevel = RiskLevel.LOW
    decision: AuditDecision = AuditDecision.CREATED
    details: dict[str, Any] = Field(default_factory=dict)
