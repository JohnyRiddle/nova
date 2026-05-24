"""Base agent contract."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.identity import AgentIdentity
from nova_core.permissions.capabilities import Capability
from nova_core.security.trust_levels import TrustLevel


class BaseAgent(BaseModel):
    name: str
    capabilities: set[str] = Field(default_factory=set)
    trust_level: TrustLevel = TrustLevel.LIMITED
    enabled: bool = True
    identity: AgentIdentity | None = None

    def model_post_init(self, __context) -> None:
        if self.identity is None:
            self.identity = AgentIdentity(
                name=self.name,
                capabilities=self.capabilities,
                enabled=self.enabled,
                trust_level=self.trust_level,
            )

    @property
    def agent_id(self) -> UUID:
        return self.identity.agent_id

    def declares_capability(self, capability: Capability | str) -> bool:
        return str(capability) in self.identity.capabilities

    async def can_handle(self, task: AgentTask) -> bool:
        return self.enabled and self.identity.enabled

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        raise NotImplementedError("Agent handle is not implemented.")

    async def handle_task(self, task: str, context: dict | None = None) -> str:
        raise NotImplementedError("Agent task handling requires AgentRuntime.")
