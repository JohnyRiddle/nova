"""Plugin registry and command matching."""

from __future__ import annotations

from dataclasses import dataclass

from nova_core.permissions import CapabilityDefinition, CapabilityRegistry
from nova_core.plugins.base import PluginBase
from nova_core.plugins.errors import PluginRegistryError
from nova_core.plugins.manifest import PluginCommand, PluginManifest


@dataclass(frozen=True)
class PluginCommandMatch:
    plugin: PluginBase
    command: PluginCommand
    args: str

    @property
    def command_risk(self):
        for capability in self.plugin.manifest.capabilities:
            if capability.id == self.command.capability:
                return capability.risk_level
        from nova_core.security import RiskLevel

        return RiskLevel.LOW


class PluginRegistry:
    def __init__(
        self,
        *,
        capability_registry: CapabilityRegistry | None = None,
        enabled_plugins: list[str] | None = None,
        disabled_plugins: list[str] | None = None,
    ) -> None:
        self.capability_registry = capability_registry or CapabilityRegistry()
        self.enabled_plugins = set(enabled_plugins or [])
        self.disabled_plugins = set(disabled_plugins or [])
        self._manifests: dict[str, PluginManifest] = {}
        self._plugins: dict[str, PluginBase] = {}

    def register_manifest(self, manifest: PluginManifest) -> None:
        plugin_id = manifest.plugin_id
        if plugin_id in self._manifests:
            raise PluginRegistryError(f"Duplicate plugin_id: {plugin_id}")
        self._manifests[plugin_id] = manifest
        self._register_capabilities(manifest)

    def register_plugin(self, plugin: PluginBase) -> None:
        manifest = plugin.manifest
        plugin_id = manifest.plugin_id
        if plugin_id in self._plugins:
            raise PluginRegistryError(f"Duplicate plugin_id: {plugin_id}")
        if plugin_id not in self._manifests:
            self._manifests[plugin_id] = manifest
            self._register_capabilities(manifest)
        self._plugins[plugin_id] = plugin

    def get(self, plugin_id: str) -> PluginBase | None:
        plugin = self._plugins.get(plugin_id)
        if plugin is None or not self._is_enabled(plugin_id):
            return None
        return plugin

    def get_manifest(self, plugin_id: str) -> PluginManifest | None:
        return self._manifests.get(plugin_id)

    def list_enabled(self) -> list[PluginBase]:
        return [
            plugin
            for plugin_id, plugin in self._plugins.items()
            if self._is_enabled(plugin_id)
        ]

    def find_command(self, command_text: str) -> PluginCommandMatch | None:
        text = command_text.strip()
        for plugin in self.list_enabled():
            for command in plugin.manifest.commands:
                prefix = command.command.strip()
                if text == prefix or text.startswith(f"{prefix} "):
                    return PluginCommandMatch(
                        plugin=plugin,
                        command=command,
                        args=text[len(prefix) :].strip(),
                    )
        return None

    def is_disabled(self, plugin_id: str) -> bool:
        return plugin_id in self.disabled_plugins

    def _is_enabled(self, plugin_id: str) -> bool:
        if plugin_id in self.disabled_plugins:
            return False
        if self.enabled_plugins and plugin_id not in self.enabled_plugins:
            return False
        return True

    def _register_capabilities(self, manifest: PluginManifest) -> None:
        for capability in manifest.capabilities:
            self.capability_registry.register(
                CapabilityDefinition(
                    name=capability.id,
                    risk_level=capability.risk_level,
                    description=capability.description,
                )
            )
