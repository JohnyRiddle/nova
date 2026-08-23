"""Internal NOVA agent manifests for deterministic orchestration."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AgentManifest(BaseModel):
    name: str
    version: str = "0.1.0"
    description: str
    capabilities: set[str] = Field(default_factory=set)
    provider: str = "local"
    risk_level: str = "low"
    requires_permissions: bool = False
    local_only: bool = True
    enabled: bool = True


def get_default_agents() -> list[AgentManifest]:
    return [
        AgentManifest(
            name="general_agent",
            description="Handles ordinary local chat and simple reasoning.",
            capabilities={"chat", "simple_chat", "complex_reasoning"},
            provider="local",
        ),
        AgentManifest(
            name="coder_agent",
            description="Handles local code generation, debugging, and refactoring tasks.",
            capabilities={"code", "code_generation", "debugging"},
            provider="local_coder",
            risk_level="medium",
        ),
        AgentManifest(
            name="memory_agent",
            description="Handles private memory recall and memory updates.",
            capabilities={"memory", "private_memory_task", "memory_read", "memory_write"},
            provider="local",
            risk_level="medium",
            requires_permissions=True,
            local_only=True,
        ),
        AgentManifest(
            name="research_agent",
            description="Handles research tasks with local-first routing and optional cloud fallback.",
            capabilities={"research", "external_research", "web_search"},
            provider="local",
            local_only=False,
        ),
        AgentManifest(
            name="file_agent",
            description="Handles local file analysis through permissioned backend tools.",
            capabilities={"file_analysis", "file_read"},
            provider="local_rag",
            risk_level="medium",
            requires_permissions=True,
            local_only=True,
        ),
        AgentManifest(
            name="voice_agent",
            description="Handles manual voice runtime tasks.",
            capabilities={"voice", "voice_transcribe", "voice_speak"},
            provider="local",
            risk_level="medium",
            requires_permissions=True,
            local_only=True,
        ),
        AgentManifest(
            name="security_agent",
            description="Handles security-sensitive triage and denial decisions.",
            capabilities={"security_sensitive", "high_risk", "unsafe_task"},
            provider="local",
            risk_level="high",
            requires_permissions=True,
            local_only=True,
        ),
    ]
