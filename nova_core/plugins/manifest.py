"""Plugin manifest models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from nova_core.security import RiskLevel, TrustLevel


class PluginCapability(BaseModel):
    id: str
    description: str
    risk_level: RiskLevel = RiskLevel.LOW

    @field_validator("risk_level", mode="before")
    @classmethod
    def parse_risk_level(cls, value: Any) -> RiskLevel:
        if isinstance(value, RiskLevel):
            return value
        return RiskLevel(str(value).upper())


class PluginCommand(BaseModel):
    command: str
    capability: str


class PluginMetadata(BaseModel):
    plugin_id: str
    name: str
    version: str
    description: str
    enabled: bool = True


class PluginManifest(BaseModel):
    plugin_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    description: str = ""
    entrypoint: str = Field(min_length=1)
    trust_level: TrustLevel = TrustLevel.LIMITED
    capabilities: list[PluginCapability] = Field(default_factory=list)
    commands: list[PluginCommand] = Field(default_factory=list)

    @field_validator("trust_level", mode="before")
    @classmethod
    def parse_trust_level(cls, value: Any) -> TrustLevel:
        if isinstance(value, TrustLevel):
            return value
        return TrustLevel[str(value).upper()]

    @field_validator("entrypoint")
    @classmethod
    def validate_entrypoint(cls, value: str) -> str:
        if ":" not in value:
            raise ValueError("Plugin entrypoint must use module:ClassName format.")
        module_name, class_name = value.split(":", 1)
        if not module_name or not class_name:
            raise ValueError("Plugin entrypoint must include module and class name.")
        return value

    def metadata(self, *, enabled: bool = True) -> PluginMetadata:
        return PluginMetadata(
            plugin_id=self.plugin_id,
            name=self.name,
            version=self.version,
            description=self.description,
            enabled=enabled,
        )
