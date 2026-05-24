"""Safe echo plugin implementation."""

from __future__ import annotations

from nova_core.plugins.base import PluginContext, PluginResult
from nova_core.plugins.manifest import PluginManifest


class EchoPlugin:
    def __init__(self, manifest: PluginManifest) -> None:
        self.manifest = manifest

    async def handle(self, command: str, args: str, context: PluginContext) -> PluginResult:
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command=command,
            success=True,
            output_text=f"Echo: {args}",
            data={"args_length": len(args)},
        )
