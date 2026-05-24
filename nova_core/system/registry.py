"""Allowlisted system command registry."""

from __future__ import annotations

from nova_core.config import AppSettings
from nova_core.permissions import Capability
from nova_core.security import RiskLevel
from nova_core.system.models import SystemCommand


class CommandRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, SystemCommand] = {}

    def register(self, command: SystemCommand) -> None:
        self._commands[command.command_id] = command

    def get(self, command_id: str) -> SystemCommand | None:
        return self._commands.get(command_id)

    def list_enabled(self) -> list[SystemCommand]:
        return [command for command in self._commands.values() if command.enabled]


def load_commands_from_settings(settings: AppSettings) -> CommandRegistry:
    registry = CommandRegistry()
    registry.register(
        SystemCommand(
            command_id="status",
            display_name="System Status",
            capability=Capability.SYSTEM_STATUS,
            risk_level=RiskLevel.LOW,
            command_type="status",
        )
    )
    registry.register(
        SystemCommand(
            command_id="list",
            display_name="List Commands",
            capability=Capability.SYSTEM_LIST_COMMANDS,
            risk_level=RiskLevel.LOW,
            command_type="list",
        )
    )

    for app_id, app in settings.system.allowed_apps.items():
        registry.register(
            SystemCommand(
                command_id=f"app.{app_id}",
                display_name=app.display_name,
                capability=Capability.SYSTEM_OPEN_APP,
                risk_level=RiskLevel.MEDIUM,
                command_type="app",
                command=app.command,
                args=list(app.args),
                requires_confirmation=settings.system.require_confirmation_for_apps,
                enabled=settings.system.enabled,
            )
        )

    for url_id, url in settings.system.allowed_urls.items():
        registry.register(
            SystemCommand(
                command_id=f"url.{url_id}",
                display_name=url.display_name,
                capability=Capability.SYSTEM_OPEN_URL,
                risk_level=RiskLevel.MEDIUM,
                command_type="url",
                url=url.url,
                requires_confirmation=settings.system.require_confirmation_for_urls,
                enabled=settings.system.enabled,
            )
        )

    return registry
