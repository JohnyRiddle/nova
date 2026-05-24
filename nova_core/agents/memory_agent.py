"""Memory agent wrapper."""

from __future__ import annotations

import asyncio

from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.memory import MemoryType
from nova_core.permissions import Capability


class MemoryAgent(BaseAgent):
    name: str = "memory"
    capabilities: set[str] = {
        Capability.MEMORY_READ,
        Capability.MEMORY_WRITE,
        Capability.MEMORY_DELETE,
        Capability.MEMORY_LIST,
    }

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type.startswith("memory.")

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        if task.task_type == "memory.remember":
            content = task.metadata.get("content", "").strip()
            item = await asyncio.to_thread(
                context.memory_service.remember,
                content,
                context.session,
                MemoryType.NOTE,
                source="agent_runtime",
            )
            return self._result(task, f"Запомнил. ID: {item.memory_id}", {"memory_id": item.memory_id})

        if task.task_type == "memory.recall":
            query = task.metadata.get("query")
            items = await asyncio.to_thread(context.memory_service.recall, context.session, query)
            if not items:
                return self._result(task, "Память пуста." if not query else "Ничего не нашел.")
            lines = []
            for item in items[-10:]:
                preview = item.content if len(item.content) <= 120 else f"{item.content[:117]}..."
                lines.append(f"{item.memory_id}: {preview}")
            return self._result(task, "\n".join(lines), {"result_count": len(items)})

        if task.task_type == "memory.forget":
            memory_id = task.metadata.get("memory_id", "").strip()
            deleted = await asyncio.to_thread(context.memory_service.forget, context.session, memory_id)
            return self._result(
                task,
                f"Забыл: {memory_id}" if deleted else f"Не нашел память: {memory_id}",
                {"memory_id": memory_id, "deleted": deleted},
            )

        return self._result(task, "Неизвестная memory-команда.", success=False, error="unknown_memory_task")

    def _result(
        self,
        task: AgentTask,
        output: str,
        data: dict | None = None,
        *,
        success: bool = True,
        error: str | None = None,
    ) -> AgentResult:
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=success,
            output_text=output,
            data=data or {},
            error=error,
        )
