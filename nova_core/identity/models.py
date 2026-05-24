"""Identity models for local NOVA installations."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from nova_core.security.trust_levels import TrustLevel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DeviceIdentity(BaseModel):
    """Stable identity for this Windows machine."""

    device_id: UUID = Field(default_factory=uuid4)
    device_name: str
    created_at: datetime = Field(default_factory=utc_now)
    trust_level: TrustLevel = TrustLevel.TRUSTED


class UserIdentity(BaseModel):
    """Minimal local user identity placeholder."""

    user_id: UUID = Field(default_factory=uuid4)
    display_name: str = "Local User"
    created_at: datetime = Field(default_factory=utc_now)
    trust_level: TrustLevel = TrustLevel.TRUSTED


class AgentIdentity(BaseModel):
    """Identity for an internal or future distributed agent."""

    agent_id: UUID = Field(default_factory=uuid4)
    name: str
    capabilities: set[str] = Field(default_factory=set)
    enabled: bool = True
    created_at: datetime = Field(default_factory=utc_now)
    trust_level: TrustLevel = TrustLevel.LIMITED


class ServiceIdentity(BaseModel):
    """Identity for an external or local service integration."""

    service_id: UUID = Field(default_factory=uuid4)
    name: str
    endpoint: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    trust_level: TrustLevel = TrustLevel.EXTERNAL
