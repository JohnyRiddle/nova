"""Runtime Control Panel schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ControlOverview(BaseModel):
    runtime: dict[str, Any]
    llm: dict[str, Any]
    desktop: dict[str, Any]
    security: dict[str, Any]
    storage: dict[str, Any]
    chat_history: dict[str, Any]
    memory_graph: dict[str, Any]
    voice_runtime: dict[str, Any]


class ControlConfig(BaseModel):
    config: dict[str, Any]


class ControlHealthFull(BaseModel):
    status: str
    checks: dict[str, Any]
    tools_registered: int | None = None
    capabilities_registered: int | None = None


class ControlAuditEvent(BaseModel):
    timestamp: str | None = None
    event_type: str | None = None
    identity: str | None = None
    capability: str | None = None
    decision: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
