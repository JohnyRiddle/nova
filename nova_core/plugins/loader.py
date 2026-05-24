"""Local plugin discovery and loading."""

from __future__ import annotations

import asyncio
import inspect
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.plugins.errors import PluginLoadError, PluginManifestError, PluginSecurityError
from nova_core.plugins.manifest import PluginManifest
from nova_core.plugins.registry import PluginRegistry
from nova_core.security import RiskLevel


class PluginLoader:
    def __init__(
        self,
        *,
        settings: AppSettings,
        registry: PluginRegistry,
        event_bus: EventBus | None = None,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self.settings = settings
        self.registry = registry
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.plugins_path = Path(settings.plugins.plugins_path)

    def discover_and_load(self) -> list[str]:
        self._publish(EventType.PLUGIN_DISCOVERY_STARTED, {"plugins_path": str(self.plugins_path)})
        if not self.settings.plugins.enabled:
            return []
        loaded: list[str] = []
        for plugin_id in self.settings.plugins.enabled_plugins:
            try:
                loaded.append(self.load_plugin(plugin_id).plugin_id)
            except Exception as exc:
                self._load_failed(plugin_id, exc)
        return loaded

    def load_plugin(self, plugin_id: str) -> PluginManifest:
        if self._is_remote(plugin_id):
            raise PluginSecurityError("Remote plugin URLs are disabled.")
        plugin_dir = self._safe_plugin_dir(plugin_id)
        manifest_path = plugin_dir / "plugin.yaml"
        if self.registry.is_disabled(plugin_id):
            self._publish(EventType.PLUGIN_DISABLED, {"plugin_id": plugin_id})
            raise PluginLoadError("Plugin is disabled.")
        if self.settings.plugins.require_manifest and not manifest_path.exists():
            raise PluginManifestError("Plugin manifest is required.")

        manifest = self._read_manifest(manifest_path)
        if manifest.plugin_id != plugin_id:
            raise PluginManifestError("Manifest plugin_id does not match plugin directory.")
        if self.registry.is_disabled(manifest.plugin_id):
            self._publish(EventType.PLUGIN_DISABLED, {"plugin_id": manifest.plugin_id})
            raise PluginLoadError("Plugin is disabled.")

        self._publish(EventType.PLUGIN_DISCOVERED, self._manifest_details(manifest))
        self._audit("plugin_discovered", manifest, AuditDecision.CREATED)
        plugin = self._load_entrypoint(plugin_dir, manifest)
        self.registry.register_manifest(manifest)
        self.registry.register_plugin(plugin)
        self._publish(EventType.PLUGIN_LOADED, self._manifest_details(manifest))
        self._audit("plugin_loaded", manifest, AuditDecision.CREATED)
        return manifest

    def _safe_plugin_dir(self, plugin_id: str) -> Path:
        base = self.plugins_path.resolve()
        candidate = (base / plugin_id).resolve()
        if base != candidate and base not in candidate.parents:
            raise PluginSecurityError("Plugin path traversal is not allowed.")
        return candidate

    def _read_manifest(self, path: Path) -> PluginManifest:
        try:
            with path.open("r", encoding="utf-8") as stream:
                raw = yaml.safe_load(stream) or {}
        except OSError as exc:
            raise PluginManifestError("Plugin manifest could not be read.") from exc
        return PluginManifest.model_validate(raw)

    def _load_entrypoint(self, plugin_dir: Path, manifest: PluginManifest) -> Any:
        if not self.settings.plugins.allow_dynamic_import:
            raise PluginLoadError("Dynamic local plugin imports are disabled.")
        module_name, class_name = manifest.entrypoint.split(":", 1)
        if self._is_remote(module_name) or "/" in module_name or "\\" in module_name:
            raise PluginSecurityError("Plugin entrypoint must be a local module name.")
        module_path = plugin_dir / f"{module_name}.py"
        if not module_path.exists():
            raise PluginLoadError("Plugin entrypoint module was not found.")

        unique_name = f"nova_local_plugin_{manifest.plugin_id}_{module_name}"
        spec = importlib.util.spec_from_file_location(unique_name, module_path)
        if spec is None or spec.loader is None:
            raise PluginLoadError("Plugin module spec could not be created.")
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(plugin_dir))
        try:
            self._exec_module(spec.loader, module)
        finally:
            try:
                sys.path.remove(str(plugin_dir))
            except ValueError:
                pass
        plugin_cls = getattr(module, class_name, None)
        if plugin_cls is None:
            raise PluginLoadError("Plugin entrypoint class was not found.")
        if len(inspect.signature(plugin_cls).parameters) >= 2:
            plugin_settings = getattr(self.settings, manifest.plugin_id.removeprefix("plugin_"), None)
            if manifest.plugin_id == "web_search":
                plugin_settings = self.settings.web
            return plugin_cls(manifest, plugin_settings)
        return plugin_cls(manifest)

    def _exec_module(self, loader: Any, module: ModuleType) -> None:
        loader.exec_module(module)

    def _load_failed(self, plugin_id: str, exc: Exception) -> None:
        payload = {"plugin_id": plugin_id, "error_category": exc.__class__.__name__}
        self._publish(EventType.PLUGIN_LOAD_FAILED, payload)
        if self.audit_logger is not None:
            self.audit_logger.log(
                AuditRecord(
                    actor_id="plugin_loader",
                    action="plugin_load_failed",
                    risk_level=RiskLevel.MEDIUM,
                    decision=AuditDecision.DENY,
                    details=payload,
                )
            )

    def _manifest_details(self, manifest: PluginManifest) -> dict:
        return {
            "plugin_id": manifest.plugin_id,
            "name": manifest.name,
            "version": manifest.version,
            "capability_count": len(manifest.capabilities),
            "command_count": len(manifest.commands),
        }

    def _audit(self, action: str, manifest: PluginManifest, decision: AuditDecision) -> None:
        if self.audit_logger is None:
            return
        self.audit_logger.log(
            AuditRecord(
                actor_id="plugin_loader",
                action=action,
                risk_level=RiskLevel.LOW,
                decision=decision,
                details=self._manifest_details(manifest),
            )
        )

    def _publish(self, event_type: EventType, payload: dict) -> None:
        if self.event_bus is None:
            return
        asyncio.run(self.event_bus.publish(BaseEvent(source="plugin_loader", event_type=event_type, payload=payload)))

    def _is_remote(self, value: str) -> bool:
        lowered = value.lower()
        return lowered.startswith("http://") or lowered.startswith("https://")
