"""Security agent placeholder."""

from __future__ import annotations

from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask


class SecurityAgent(BaseAgent):
    name: str = "security"

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type == "security.check"

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        output = "\n".join(
            [
                f"Session: {context.session.session_id}",
                f"Device trust: {context.session.trust_level.name}",
                "Permissions: capability registry + default-deny policy active",
                f"Audit log: {context.settings.audit.log_path}",
            ]
        )
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=True,
            output_text=output,
            data={"safe_status": True},
        )
