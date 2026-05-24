from nova_core.config import AppSettings
from nova_core.security import RiskLevel
from nova_core.system import CommandRegistry, SystemCommand, load_commands_from_settings


def test_registry_loads_allowed_apps() -> None:
    registry = load_commands_from_settings(AppSettings())

    assert registry.get("app.browser").display_name == "Browser"
    assert registry.get("app.vscode").command == "code"
    assert registry.get("app.notepad").args == []


def test_registry_loads_allowed_urls() -> None:
    registry = load_commands_from_settings(AppSettings())

    assert registry.get("url.google").url == "https://www.google.com"
    assert registry.get("url.github").display_name == "GitHub"


def test_registry_lists_only_enabled_commands() -> None:
    registry = CommandRegistry()
    registry.register(
        SystemCommand(
            command_id="enabled",
            display_name="Enabled",
            capability="system.status",
            risk_level=RiskLevel.LOW,
            command_type="status",
            enabled=True,
        )
    )
    registry.register(
        SystemCommand(
            command_id="disabled",
            display_name="Disabled",
            capability="system.status",
            risk_level=RiskLevel.LOW,
            command_type="status",
            enabled=False,
        )
    )

    assert [command.command_id for command in registry.list_enabled()] == ["enabled"]
