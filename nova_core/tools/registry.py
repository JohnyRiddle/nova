"""Permission-gated tool registry."""

from __future__ import annotations

from typing import Any

from nova_core.audit import AuditDecision, AuditRecord
from nova_core.permissions import ConfirmationFlow, PermissionDecision
from nova_core.security import RiskLevel
from nova_core.tools.base import Tool, ToolContext
from nova_core.tools.errors import ToolError, ToolPermissionError
from nova_core.tools.result import ToolResult


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[Tool]:
        return list(self._tools.values())

    def execute(self, name: str, payload: dict[str, Any], context: ToolContext) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(ok=False, tool=name, error="ToolNotFound")
        details = self._details(tool, payload)
        self._audit(context, "tool_call_requested", tool, AuditDecision.CREATED, details)
        decision = context.permission_engine.evaluate(
            actor_id=str(context.session.user_id),
            trust_level=context.session.trust_level,
            capability=tool.capability,
            risk_level=tool.risk_level,
            target=tool.name,
            context=details,
            agent_capabilities={tool.capability},
        )
        final = decision.decision
        if final is PermissionDecision.REQUIRE_CONFIRMATION and context.confirmation_provider is not None:
            final = ConfirmationFlow(context.confirmation_provider, context.audit_logger).resolve(decision)
        if final is not PermissionDecision.ALLOW:
            self._audit(context, "tool_call_denied", tool, AuditDecision.DENY, {**details, "decision": final.value})
            return ToolResult(ok=False, tool=tool.name, error="ToolPermissionDenied")
        try:
            result = tool.execute(payload, context)
        except (ToolError, OSError) as exc:
            self._audit(context, "tool_call_failed", tool, AuditDecision.DENY, {**details, "error_category": exc.__class__.__name__})
            return ToolResult(ok=False, tool=tool.name, error=exc.__class__.__name__)
        self._audit(context, "tool_call_completed", tool, AuditDecision.EXECUTED, {**details, "success": result.ok})
        return result

    def _details(self, tool: Tool, payload: dict[str, Any]) -> dict:
        return {
            "tool": tool.name,
            "capability": str(tool.capability),
            "risk_level": tool.risk_level,
            "payload_keys": sorted(payload.keys()),
        }

    def _audit(self, context: ToolContext, action: str, tool: Tool, decision: AuditDecision, details: dict) -> None:
        context.audit_logger.log(
            AuditRecord(
                session_id=context.session.session_id,
                actor_id=str(context.session.user_id),
                device_id=context.session.device_id,
                action=action,
                risk_level=tool.risk_level,
                decision=decision,
                details=details,
            )
        )
