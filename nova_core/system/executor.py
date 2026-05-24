"""Safe allowlist-only system command executor."""

from __future__ import annotations

import asyncio
import platform
import socket
import subprocess
import webbrowser

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings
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
from nova_core.security import RiskLevel
from nova_core.system.errors import SystemCommandDenied, SystemCommandExecutionError
from nova_core.system.models import SystemCommand, SystemCommandResult
from nova_core.system.registry import CommandRegistry


class SafeCommandExecutor:
    def __init__(
        self,
        *,
        settings: AppSettings,
        registry: CommandRegistry,
        permission_engine: PermissionEngine,
        audit_logger: AuditLogger,
        event_bus: EventBus,
        confirmation_provider: ConfirmationProvider | None = None,
    ) -> None:
        self.settings = settings
        self.registry = registry
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus
        self.confirmation_provider = confirmation_provider or StaticConfirmationProvider(approved=False)

    def execute(self, command_id: str, session: SessionIdentity) -> SystemCommandResult:
        safe_id = command_id.strip().lower()
        self._publish(EventType.SYSTEM_COMMAND_REQUESTED, {"command_id": safe_id})
        self._audit(session, "system_command_requested", safe_id, None, AuditDecision.CREATED)

        command = self.registry.get(safe_id)
        if command is None:
            return self._deny(session, safe_id, None, "Command is not allowlisted.")
        if not command.enabled:
            return self._deny(session, safe_id, command, "Command is disabled.")
        if self.settings.system.allow_arbitrary_shell:
            return self._deny(session, safe_id, command, "Arbitrary shell is not available in MVP.")

        result = self.permission_engine.evaluate(
            actor_id=str(session.user_id),
            trust_level=session.trust_level,
            capability=command.capability,
            target=command.command_id,
            context=self._safe_details(command),
            agent_capabilities={command.capability},
        )
        decision = result.decision
        if decision is PermissionDecision.REQUIRE_CONFIRMATION or command.requires_confirmation:
            if result.decision is PermissionDecision.REQUIRE_CONFIRMATION:
                decision = ConfirmationFlow(self.confirmation_provider, self.audit_logger).resolve(result)
            else:
                approved = self.confirmation_provider.confirm(
                    ConfirmationPrompt(
                        action=str(command.capability),
                        target=command.command_id,
                        risk=str(command.risk_level),
                        reason="Command requires confirmation by configuration.",
                    )
                )
                decision = PermissionDecision.ALLOW if approved else PermissionDecision.DENY
        if decision is not PermissionDecision.ALLOW:
            return self._deny(session, safe_id, command, "Command denied by permission or confirmation.")

        self._publish(EventType.SYSTEM_COMMAND_ALLOWED, self._safe_details(command))
        self._audit(session, "system_command_allowed", safe_id, command, AuditDecision.ALLOW)
        self._publish(EventType.SYSTEM_COMMAND_STARTED, self._safe_details(command))
        self._audit(session, "system_command_started", safe_id, command, AuditDecision.CREATED)

        try:
            result = self._execute_allowed(command)
        except (SystemCommandDenied, SystemCommandExecutionError) as exc:
            failure = SystemCommandResult(
                command_id=safe_id,
                success=False,
                message="System command failed safely.",
                error=exc.__class__.__name__,
            )
            self._publish(EventType.SYSTEM_COMMAND_FAILED, {**self._safe_details(command), "error": failure.error})
            self._audit(session, "system_command_failed", safe_id, command, AuditDecision.DENY, failure.error)
            return failure

        self._publish(EventType.SYSTEM_COMMAND_COMPLETED, {**self._safe_details(command), "success": result.success})
        self._audit(session, "system_command_completed", safe_id, command, AuditDecision.EXECUTED)
        return result

    def _execute_allowed(self, command: SystemCommand) -> SystemCommandResult:
        if command.command_type == "status":
            message = "\n".join(
                [
                    f"OS: {platform.system()} {platform.release()}",
                    f"Hostname: {socket.gethostname()}",
                    f"System commands enabled: {self.settings.system.enabled}",
                    "Arbitrary shell disabled: true",
                ]
            )
            return SystemCommandResult(command_id=command.command_id, success=True, message=message)

        if command.command_type == "list":
            commands = ", ".join(command.command_id for command in self.registry.list_enabled())
            self._publish(EventType.SYSTEM_COMMAND_LISTED, {"count": len(self.registry.list_enabled())})
            return SystemCommandResult(
                command_id=command.command_id,
                success=True,
                message=f"Allowed commands: {commands}",
            )

        if command.command_type == "url":
            if not command.url:
                raise SystemCommandDenied("URL command missing URL.")
            opened = webbrowser.open(command.url)
            return SystemCommandResult(
                command_id=command.command_id,
                success=bool(opened),
                message=f"Opened URL: {command.display_name}" if opened else "Could not open URL.",
                error=None if opened else "OpenUrlFailed",
            )

        if command.command_type == "app":
            if not command.command:
                raise SystemCommandDenied("App command missing executable.")
            try:
                subprocess.Popen([command.command, *command.args], shell=False)
            except OSError as exc:
                raise SystemCommandExecutionError("Allowlisted app could not be started.") from exc
            return SystemCommandResult(
                command_id=command.command_id,
                success=True,
                message=f"Opened app: {command.display_name}",
            )

        raise SystemCommandDenied("Unsupported system command type.")

    def _deny(
        self,
        session: SessionIdentity,
        command_id: str,
        command: SystemCommand | None,
        reason: str,
    ) -> SystemCommandResult:
        details = {"command_id": command_id, "reason": reason}
        if command is not None:
            details.update(self._safe_details(command))
        self._publish(EventType.SYSTEM_COMMAND_DENIED, details)
        self._audit(session, "system_command_denied", command_id, command, AuditDecision.DENY, reason)
        return SystemCommandResult(
            command_id=command_id,
            success=False,
            message="Команда не разрешена или не найдена.",
            error="SystemCommandDenied",
        )

    def _safe_details(self, command: SystemCommand) -> dict:
        return {
            "command_id": command.command_id,
            "command_type": command.command_type,
            "capability": str(command.capability),
            "risk_level": command.risk_level,
            "requires_confirmation": command.requires_confirmation,
        }

    def _audit(
        self,
        session: SessionIdentity,
        action: str,
        command_id: str,
        command: SystemCommand | None,
        decision: AuditDecision,
        error: str | None = None,
    ) -> None:
        details = {"command_id": command_id}
        if command is not None:
            details.update(self._safe_details(command))
        if error:
            details["error_category"] = error
        self.audit_logger.log(
            AuditRecord(
                session_id=session.session_id,
                actor_id=str(session.user_id),
                device_id=session.device_id,
                action=action,
                risk_level=command.risk_level if command else RiskLevel.MEDIUM,
                decision=decision,
                details=details,
            )
        )

    def _publish(self, event_type: EventType, payload: dict) -> None:
        asyncio.run(self.event_bus.publish(BaseEvent(source="safe_command_executor", event_type=event_type, payload=payload)))
