from pathlib import Path

import pytest

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, PluginsSettings
from nova_core.events import EventBus
from nova_core.plugins import PluginLoader, PluginRegistry
from nova_core.plugins.errors import PluginManifestError, PluginSecurityError


def make_loader(tmp_path, *, plugins_path=None, enabled_plugins=None):
    settings = AppSettings(
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        plugins=PluginsSettings(
            plugins_path=plugins_path or Path("plugins"),
            enabled_plugins=enabled_plugins or ["example_echo"],
        ),
    )
    registry = PluginRegistry(enabled_plugins=settings.plugins.enabled_plugins)
    loader = PluginLoader(
        settings=settings,
        registry=registry,
        event_bus=EventBus(),
        audit_logger=AuditLogger(settings.audit.log_path),
    )
    return loader, registry


def test_loader_rejects_missing_manifest(tmp_path) -> None:
    plugin_dir = tmp_path / "plugins" / "missing"
    plugin_dir.mkdir(parents=True)
    loader, _ = make_loader(tmp_path, plugins_path=tmp_path / "plugins", enabled_plugins=["missing"])

    with pytest.raises(PluginManifestError):
        loader.load_plugin("missing")


def test_loader_rejects_path_traversal(tmp_path) -> None:
    loader, _ = make_loader(tmp_path, plugins_path=tmp_path / "plugins")

    with pytest.raises(PluginSecurityError):
        loader.load_plugin("../outside")


def test_loader_rejects_remote_url(tmp_path) -> None:
    loader, _ = make_loader(tmp_path)

    with pytest.raises(PluginSecurityError):
        loader.load_plugin("https://example.com/plugin")


def test_loader_loads_example_echo() -> None:
    settings = AppSettings(plugins=PluginsSettings(plugins_path=Path("plugins")))
    registry = PluginRegistry(enabled_plugins=settings.plugins.enabled_plugins)
    loader = PluginLoader(settings=settings, registry=registry)

    manifest = loader.load_plugin("example_echo")

    assert manifest.plugin_id == "example_echo"
    assert registry.get("example_echo") is not None
    assert registry.capability_registry.contains("plugin.example_echo.echo")
