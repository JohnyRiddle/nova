import pytest
from pydantic import ValidationError

from nova_core.plugins import PluginManifest
from nova_core.security import RiskLevel, TrustLevel


def test_manifest_validates_lowercase_values() -> None:
    manifest = PluginManifest.model_validate(
        {
            "plugin_id": "example_echo",
            "name": "Example Echo",
            "version": "0.1.0",
            "description": "Echo plugin",
            "entrypoint": "plugin:ExampleEchoPlugin",
            "trust_level": "limited",
            "capabilities": [
                {
                    "id": "plugin.example_echo.echo",
                    "description": "Echo input",
                    "risk_level": "low",
                }
            ],
            "commands": [
                {"command": "/plugin echo", "capability": "plugin.example_echo.echo"}
            ],
        }
    )

    assert manifest.plugin_id == "example_echo"
    assert manifest.trust_level is TrustLevel.LIMITED
    assert manifest.capabilities[0].risk_level is RiskLevel.LOW


def test_manifest_without_plugin_id_rejected() -> None:
    with pytest.raises(ValidationError):
        PluginManifest.model_validate(
            {
                "name": "Broken",
                "version": "0.1.0",
                "entrypoint": "plugin:Broken",
            }
        )
