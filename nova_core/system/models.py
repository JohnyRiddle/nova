"""System command models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from nova_core.security import RiskLevel


class SystemCommand(BaseModel):
    command_id: str
    display_name: str
    capability: str
    risk_level: RiskLevel
    command_type: str
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    url: str | None = None
    requires_confirmation: bool = False
    enabled: bool = True


class SystemCommandResult(BaseModel):
    command_id: str
    success: bool
    message: str
    return_code: int | None = None
    error: str | None = None
