"""Plugin agent backed by PluginRuntime."""

from __future__ import annotations

from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask


class PluginAgent(BaseAgent):
    name: str = "plugin"
    capabilities: set[str] = set()

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type == "plugin.command"

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        if context.plugin_runtime is None:
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Plugin runtime is not available.",
                error="PluginRuntimeUnavailable",
            )

        result = await context.plugin_runtime.dispatch(task.input_text, context.session)
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=result.success,
            output_text=result.output_text,
            data=result.data,
            error=result.error,
        )
