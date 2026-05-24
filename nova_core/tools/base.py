"""Tool interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings
from nova_core.events import EventBus
from nova_core.identity import SessionIdentity
from nova_core.permissions import PermissionEngine
from nova_core.permissions.confirmation import ConfirmationProvider
from nova_core.security import RiskLevel
from nova_core.tools.result import ToolResult


@dataclass
class ToolContext:
    session: SessionIdentity
    settings: AppSettings
    permission_engine: PermissionEngine
    audit_logger: AuditLogger
    event_bus: EventBus
    confirmation_provider: ConfirmationProvider | None = None


class Tool(Protocol):
    name: str
    description: str
    capability: str
    risk_level: RiskLevel

    def execute(self, payload: dict[str, Any], context: ToolContext) -> ToolResult:
        ...
