import pytest

from nova_core.permissions import CapabilityRegistry
from nova_core.plugins import PluginManifest, PluginRegistry, PluginResult
from nova_core.plugins.errors import PluginRegistryError


class DummyPlugin:
    def __init__(self, manifest: PluginManifest) -> None:
        self.manifest = manifest

    async def handle(self, command, args, context):
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command=command,
            success=True,
            output_text=args,
        )


def make_manifest(plugin_id: str = "example_echo") -> PluginManifest:
    return PluginManifest.model_validate(
        {
            "plugin_id": plugin_id,
            "name": "Example Echo",
            "version": "0.1.0",
            "description": "Echo plugin",
            "entrypoint": "plugin:ExampleEchoPlugin",
            "trust_level": "limited",
            "capabilities": [
                {
                    "id": f"plugin.{plugin_id}.echo",
                    "description": "Echo input",
                    "risk_level": "low",
                }
            ],
            "commands": [{"command": "/plugin echo", "capability": f"plugin.{plugin_id}.echo"}],
        }
    )


def test_registry_registers_plugin_and_capability() -> None:
    capability_registry = CapabilityRegistry()
    registry = PluginRegistry(capability_registry=capability_registry)
    manifest = make_manifest()

    registry.register_plugin(DummyPlugin(manifest))

    assert registry.get("example_echo") is not None
    assert capability_registry.contains("plugin.example_echo.echo")


def test_duplicate_plugin_id_rejected() -> None:
    registry = PluginRegistry()
    manifest = make_manifest()
    registry.register_plugin(DummyPlugin(manifest))

    with pytest.raises(PluginRegistryError):
        registry.register_plugin(DummyPlugin(manifest))


def test_disabled_plugin_not_selected() -> None:
    registry = PluginRegistry(disabled_plugins=["example_echo"])
    registry.register_plugin(DummyPlugin(make_manifest()))

    assert registry.get("example_echo") is None
    assert registry.find_command("/plugin echo hello") is None
