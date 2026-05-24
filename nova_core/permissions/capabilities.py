"""Central capability names and registry for NOVA actions."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from nova_core.security.risk import RiskLevel


class Capability(StrEnum):
    VOICE_LISTEN = "voice.listen"
    VOICE_TRANSCRIBE = "voice.transcribe"
    VOICE_SPEAK = "voice.speak"
    VOICE_TOGGLE = "voice.toggle"
    VOICE_RECORD = "voice.record"
    LLM_QUERY = "llm.query"
    LLM_LOCAL_GENERATE = "llm.local.generate"
    LLM_CLOUD_GENERATE = "llm.cloud.generate"
    SYSTEM_STATUS = "system.status"
    SYSTEM_LIST_COMMANDS = "system.list_commands"
    SYSTEM_OPEN_APP = "system.open_app"
    SYSTEM_OPEN_URL = "system.open_url"
    SYSTEM_RUN_COMMAND = "system.run_command"
    SYSTEM_READ_FILE = "system.read_file"
    SYSTEM_WRITE_FILE = "system.write_file"
    SYSTEM_DELETE_FILE = "system.delete_file"
    TOOL_LIST_DIRECTORY = "tool.list_directory"
    TOOL_READ_FILE = "tool.read_file"
    TOOL_WRITE_FILE = "tool.write_file"
    TOOL_OPEN_URL = "tool.open_url"
    TOOL_OPEN_APP = "tool.open_app"
    TOOL_RUN_COMMAND = "tool.run_command"
    WEB_SEARCH = "web.search"
    MEMORY_READ = "memory.read"
    MEMORY_WRITE = "memory.write"
    MEMORY_DELETE = "memory.delete"
    MEMORY_LIST = "memory.list"


class CapabilityDefinition(BaseModel):
    name: Capability | str
    risk_level: RiskLevel
    description: str
    private_memory: bool = False


class CapabilityRegistry:
    """Registry of all known technical capabilities."""

    def __init__(self, definitions: list[CapabilityDefinition] | None = None) -> None:
        self._definitions: dict[str, CapabilityDefinition] = {}
        for definition in definitions or default_capabilities():
            self.register(definition)

    def register(self, definition: CapabilityDefinition) -> None:
        self._definitions[str(definition.name)] = definition

    def get(self, capability: Capability | str) -> CapabilityDefinition | None:
        return self._definitions.get(str(capability))

    def contains(self, capability: Capability | str) -> bool:
        return str(capability) in self._definitions

    def risk_for(self, capability: Capability | str) -> RiskLevel | None:
        definition = self.get(capability)
        return definition.risk_level if definition else None

    def all(self) -> list[CapabilityDefinition]:
        return list(self._definitions.values())


def default_capabilities() -> list[CapabilityDefinition]:
    return [
        CapabilityDefinition(
            name=Capability.VOICE_LISTEN,
            risk_level=RiskLevel.MEDIUM,
            description="Listen for local voice input.",
        ),
        CapabilityDefinition(
            name=Capability.VOICE_TRANSCRIBE,
            risk_level=RiskLevel.MEDIUM,
            description="Transcribe local voice input.",
        ),
        CapabilityDefinition(
            name=Capability.VOICE_SPEAK,
            risk_level=RiskLevel.LOW,
            description="Speak a response through local audio output.",
        ),
        CapabilityDefinition(
            name=Capability.VOICE_TOGGLE,
            risk_level=RiskLevel.LOW,
            description="Enable or disable voice mode.",
        ),
        CapabilityDefinition(
            name=Capability.VOICE_RECORD,
            risk_level=RiskLevel.MEDIUM,
            description="Record microphone audio after an explicit user command.",
        ),
        CapabilityDefinition(
            name=Capability.LLM_QUERY,
            risk_level=RiskLevel.LOW,
            description="Query the configured LLM provider.",
        ),
        CapabilityDefinition(
            name=Capability.LLM_LOCAL_GENERATE,
            risk_level=RiskLevel.LOW,
            description="Generate a response with a local LLM provider.",
        ),
        CapabilityDefinition(
            name=Capability.LLM_CLOUD_GENERATE,
            risk_level=RiskLevel.MEDIUM,
            description="Generate a response with a cloud LLM provider.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_STATUS,
            risk_level=RiskLevel.LOW,
            description="Read safe system status.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_LIST_COMMANDS,
            risk_level=RiskLevel.LOW,
            description="List allowlisted system commands.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_OPEN_APP,
            risk_level=RiskLevel.MEDIUM,
            description="Open an allowlisted local application.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_OPEN_URL,
            risk_level=RiskLevel.MEDIUM,
            description="Open an allowlisted URL.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_RUN_COMMAND,
            risk_level=RiskLevel.HIGH,
            description="Request execution of a local system command.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_READ_FILE,
            risk_level=RiskLevel.MEDIUM,
            description="Read a local file.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_WRITE_FILE,
            risk_level=RiskLevel.HIGH,
            description="Write a local file.",
        ),
        CapabilityDefinition(
            name=Capability.SYSTEM_DELETE_FILE,
            risk_level=RiskLevel.CRITICAL,
            description="Delete a local file or directory.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_LIST_DIRECTORY,
            risk_level=RiskLevel.LOW,
            description="List files inside an allowed local directory.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_READ_FILE,
            risk_level=RiskLevel.MEDIUM,
            description="Read a file from an allowed local directory.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_WRITE_FILE,
            risk_level=RiskLevel.HIGH,
            description="Write a file inside an allowed local directory.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_OPEN_URL,
            risk_level=RiskLevel.MEDIUM,
            description="Open a URL through a local browser.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_OPEN_APP,
            risk_level=RiskLevel.MEDIUM,
            description="Open an allowlisted local app.",
        ),
        CapabilityDefinition(
            name=Capability.TOOL_RUN_COMMAND,
            risk_level=RiskLevel.HIGH,
            description="Run an allowlisted local command without shell.",
        ),
        CapabilityDefinition(
            name=Capability.WEB_SEARCH,
            risk_level=RiskLevel.LOW,
            description="Search the web.",
        ),
        CapabilityDefinition(
            name=Capability.MEMORY_READ,
            risk_level=RiskLevel.MEDIUM,
            description="Read assistant memory.",
            private_memory=True,
        ),
        CapabilityDefinition(
            name=Capability.MEMORY_WRITE,
            risk_level=RiskLevel.HIGH,
            description="Write assistant memory.",
            private_memory=True,
        ),
        CapabilityDefinition(
            name=Capability.MEMORY_DELETE,
            risk_level=RiskLevel.HIGH,
            description="Delete assistant memory.",
            private_memory=True,
        ),
        CapabilityDefinition(
            name=Capability.MEMORY_LIST,
            risk_level=RiskLevel.MEDIUM,
            description="List assistant memory.",
            private_memory=True,
        ),
    ]
