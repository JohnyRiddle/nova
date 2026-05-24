"""Plugin base contracts and safe context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel, Field

from nova_core.audit import AuditLogger
from nova_core.events import EventBus
from nova_core.identity import SessionIdentity
from nova_core.permissions import PermissionEngine
from nova_core.plugins.manifest import PluginManifest


@dataclass
class PluginContext:
    session: SessionIdentity
    event_bus: EventBus
    audit_logger: AuditLogger
    permission_engine: PermissionEngine
    memory_service: Any | None = None
    llm_service: Any | None = None


class PluginResult(BaseModel):
    plugin_id: str
    command: str
    success: bool
    output_text: str
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class PluginBase(Protocol):
    manifest: PluginManifest

    async def handle(
        self,
        command: str,
        args: str,
        context: PluginContext,
    ) -> PluginResult:
        ...
