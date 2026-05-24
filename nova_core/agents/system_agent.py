"""System agent backed by SafeCommandExecutor."""

from __future__ import annotations

import asyncio

from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.permissions import Capability


class SystemAgent(BaseAgent):
    name: str = "system"
    capabilities: set[str] = {
        Capability.SYSTEM_STATUS,
        Capability.SYSTEM_LIST_COMMANDS,
        Capability.SYSTEM_OPEN_APP,
        Capability.SYSTEM_OPEN_URL,
    }

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type == "system.placeholder"

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        command_id = self._parse_command_id(task.input_text)
        if command_id is None or context.system_executor is None:
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Команда не разрешена или не найдена.",
                data={"command_id": command_id},
                error="UnknownSystemCommand",
            )

        result = await asyncio.to_thread(context.system_executor.execute, command_id, context.session)
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=result.success,
            output_text=result.message,
            data={"command_id": result.command_id, "return_code": result.return_code},
            error=result.error,
        )

    def _parse_command_id(self, input_text: str) -> str | None:
        parts = input_text.strip().split()
        if len(parts) < 2 or parts[0].lower() != "/system":
            return None
        if parts[1].lower() == "status":
            return "status"
        if parts[1].lower() == "list":
            return "list"
        if len(parts) >= 4 and parts[1].lower() == "open" and parts[2].lower() == "app":
            return f"app.{parts[3].lower()}"
        if len(parts) >= 4 and parts[1].lower() == "open" and parts[2].lower() == "url":
            return f"url.{parts[3].lower()}"
        return None
