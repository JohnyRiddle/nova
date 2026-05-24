"""Plugin command runtime."""

from __future__ import annotations

import asyncio
from pathlib import Path

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.permissions import (
    ConfirmationFlow,
    ConfirmationPrompt,
    ConfirmationProvider,
    PermissionDecision,
    PermissionEngine,
)
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.plugins.base import PluginContext, PluginResult
from nova_core.plugins.registry import PluginCommandMatch, PluginRegistry
from nova_core.security import RiskLevel


class PluginRuntime:
    def __init__(
        self,
        *,
        registry: PluginRegistry,
        permission_engine: PermissionEngine,
        audit_logger: AuditLogger,
        event_bus: EventBus,
        plugins_enabled: bool = True,
        plugins_path: str | Path = "./plugins",
        allow_remote_plugins: bool = False,
        memory_service=None,
        llm_service=None,
        confirmation_provider: ConfirmationProvider | None = None,
    ) -> None:
        self.registry = registry
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus
        self.plugins_enabled = plugins_enabled
        self.plugins_path = Path(plugins_path)
        self.allow_remote_plugins = allow_remote_plugins
        self.memory_service = memory_service
        self.llm_service = llm_service
        self.confirmation_provider = confirmation_provider or StaticConfirmationProvider(approved=False)

    async def dispatch(self, command_text: str, session: SessionIdentity) -> PluginResult:
        command_text = command_text.strip()
        if command_text.lower() == "/plugin list":
            return await self._list_plugins(session)
        if command_text.lower() == "/plugin status":
            return await self._status(session)

        match = self.registry.find_command(command_text)
        if match is None:
            await self._publish(EventType.PLUGIN_COMMAND_DENIED, {"command": self._safe_command(command_text)})
            self._audit(
                session,
                "plugin_command_denied",
                AuditDecision.DENY,
                RiskLevel.MEDIUM,
                {"command": self._safe_command(command_text), "reason": "unknown_command"},
            )
            return PluginResult(
                plugin_id="unknown",
                command=self._safe_command(command_text),
                success=False,
                output_text="Plugin command not found.",
                error="PluginCommandNotFound",
            )

        details = self._match_details(match)
        await self._publish(EventType.PLUGIN_COMMAND_RECEIVED, details)
        self._audit(session, "plugin_command_received", AuditDecision.CREATED, match.command_risk, details)

        permission = self.permission_engine.evaluate(
            actor_id=str(session.user_id),
            trust_level=session.trust_level,
            capability=match.command.capability,
            target=match.plugin.manifest.plugin_id,
            context=details,
            agent_capabilities={match.command.capability},
        )
        decision = permission.decision
        if decision is PermissionDecision.REQUIRE_CONFIRMATION:
            decision = ConfirmationFlow(self.confirmation_provider, self.audit_logger).resolve(permission)

        if decision is not PermissionDecision.ALLOW:
            denied_details = {**details, "decision": decision.value}
            await self._publish(EventType.PLUGIN_COMMAND_DENIED, denied_details)
            self._audit(session, "plugin_command_denied", AuditDecision.DENY, permission.risk.level, denied_details)
            return PluginResult(
                plugin_id=match.plugin.manifest.plugin_id,
                command=match.command.command,
                success=False,
                output_text="Plugin action denied.",
                error="PluginPermissionDenied",
            )

        allowed_details = {**details, "decision": decision.value}
        await self._publish(EventType.PLUGIN_COMMAND_ALLOWED, allowed_details)
        self._audit(session, "plugin_command_allowed", AuditDecision.ALLOW, permission.risk.level, allowed_details)
        await self._publish(EventType.PLUGIN_COMMAND_STARTED, details)

        try:
            result = await match.plugin.handle(
                match.command.command,
                match.args,
                PluginContext(
                    session=session,
                    event_bus=self.event_bus,
                    audit_logger=self.audit_logger,
                    permission_engine=self.permission_engine,
                    memory_service=self.memory_service,
                    llm_service=self.llm_service,
                ),
            )
        except Exception as exc:
            failed_details = {**details, "error_category": exc.__class__.__name__}
            await self._publish(EventType.PLUGIN_COMMAND_FAILED, failed_details)
            self._audit(session, "plugin_command_failed", AuditDecision.DENY, RiskLevel.MEDIUM, failed_details)
            return PluginResult(
                plugin_id=match.plugin.manifest.plugin_id,
                command=match.command.command,
                success=False,
                output_text="Plugin command failed safely.",
                error=exc.__class__.__name__,
            )

        completed_details = {**details, "success": result.success}
        await self._publish(EventType.PLUGIN_COMMAND_COMPLETED, completed_details)
        self._audit(
            session,
            "plugin_command_completed" if result.success else "plugin_command_failed",
            AuditDecision.EXECUTED if result.success else AuditDecision.DENY,
            permission.risk.level,
            completed_details,
        )
        return result

    async def _list_plugins(self, session: SessionIdentity) -> PluginResult:
        plugins = self.registry.list_enabled()
        data = {
            "plugins": [
                plugin.manifest.metadata(enabled=True).model_dump(mode="json")
                for plugin in plugins
            ],
            "loaded_count": len(plugins),
        }
        self._audit(session, "plugin_command_completed", AuditDecision.EXECUTED, RiskLevel.LOW, {"command": "/plugin list", "loaded_count": len(plugins)})
        return PluginResult(
            plugin_id="plugin_runtime",
            command="/plugin list",
            success=True,
            output_text="Enabled plugins: " + (", ".join(item["plugin_id"] for item in data["plugins"]) or "none"),
            data=data,
        )

    async def _status(self, session: SessionIdentity) -> PluginResult:
        data = {
            "plugins_enabled": self.plugins_enabled,
            "plugins_path": str(self.plugins_path),
            "loaded_count": len(self.registry.list_enabled()),
            "remote_plugins_enabled": self.allow_remote_plugins,
        }
        self._audit(session, "plugin_command_completed", AuditDecision.EXECUTED, RiskLevel.LOW, {"command": "/plugin status", "loaded_count": data["loaded_count"]})
        return PluginResult(
            plugin_id="plugin_runtime",
            command="/plugin status",
            success=True,
            output_text="\n".join(
                [
                    f"Plugins enabled: {str(self.plugins_enabled).lower()}",
                    f"Plugins path: {self.plugins_path}",
                    f"Loaded plugins: {data['loaded_count']}",
                    f"Remote plugins disabled: {str(not self.allow_remote_plugins).lower()}",
                ]
            ),
            data=data,
        )

    def _match_details(self, match: PluginCommandMatch) -> dict:
        return {
            "plugin_id": match.plugin.manifest.plugin_id,
            "command": match.command.command,
            "args_length": len(match.args),
            "capability": match.command.capability,
            "risk_level": match.command_risk,
        }

    def _safe_command(self, command_text: str) -> str:
        parts = command_text.split()
        return " ".join(parts[:2]) if parts else ""

    def _audit(
        self,
        session: SessionIdentity,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        self.audit_logger.log(
            AuditRecord(
                session_id=session.session_id,
                actor_id=str(session.user_id),
                device_id=session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )

    async def _publish(self, event_type: EventType, payload: dict) -> None:
        await self.event_bus.publish(BaseEvent(source="plugin_runtime", event_type=event_type, payload=payload))
