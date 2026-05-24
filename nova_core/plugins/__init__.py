"""Local plugin system."""

from nova_core.plugins.base import PluginBase, PluginContext, PluginResult
from nova_core.plugins.loader import PluginLoader
from nova_core.plugins.manifest import PluginCapability, PluginCommand, PluginManifest, PluginMetadata
from nova_core.plugins.registry import PluginCommandMatch, PluginRegistry
from nova_core.plugins.runtime import PluginRuntime

__all__ = [
    "PluginBase",
    "PluginCapability",
    "PluginCommand",
    "PluginCommandMatch",
    "PluginContext",
    "PluginLoader",
    "PluginManifest",
    "PluginMetadata",
    "PluginRegistry",
    "PluginResult",
    "PluginRuntime",
]
