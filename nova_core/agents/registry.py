"""Agent registry."""

from __future__ import annotations

import asyncio

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentTask
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.security import RiskLevel


class AgentRegistry:
    def __init__(
        self,
        *,
        event_bus: EventBus | None = None,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self._agents: dict[str, BaseAgent] = {}
        self.event_bus = event_bus
        self.audit_logger = audit_logger

    def register(self, agent: BaseAgent) -> None:
        self._agents[str(agent.agent_id)] = agent
        self._agents[agent.name.lower()] = agent
        details = {
            "agent_id": str(agent.agent_id),
            "agent_name": agent.name,
            "enabled": agent.enabled,
            "capability_count": len(agent.identity.capabilities),
        }
        if self.audit_logger is not None:
            self.audit_logger.log(
                AuditRecord(
                    actor_id=str(agent.agent_id),
                    agent_id=agent.agent_id,
                    action="agent_registered",
                    risk_level=RiskLevel.LOW,
                    decision=AuditDecision.CREATED,
                    details=details,
                )
            )
        if self.event_bus is not None:
            asyncio.run(
                self.event_bus.publish(
                    BaseEvent(source="agent_registry", event_type=EventType.AGENT_REGISTERED, payload=details)
                )
            )

    def get(self, agent_id: str) -> BaseAgent | None:
        return self._agents.get(agent_id) or self._agents.get(agent_id.lower())

    def list_enabled(self) -> list[BaseAgent]:
        unique = {str(agent.agent_id): agent for agent in self._agents.values()}
        return [agent for agent in unique.values() if agent.enabled and agent.identity.enabled]

    async def find_capable(self, task: AgentTask) -> BaseAgent | None:
        for agent in self.list_enabled():
            if await agent.can_handle(task):
                return agent
        return None
