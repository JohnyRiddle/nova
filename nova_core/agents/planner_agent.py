"""Rule-based planner agent."""

from __future__ import annotations

from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.permissions import Capability


class PlannerAgent(BaseAgent):
    name: str = "planner"
    capabilities: set[str] = {Capability.LLM_LOCAL_GENERATE, Capability.LLM_CLOUD_GENERATE}

    def route(self, task: AgentTask) -> AgentTask:
        text = task.input_text.strip()
        lowered = text.lower()
        task_type = "chat.message"
        metadata = dict(task.metadata)

        if lowered.startswith("/remember"):
            task_type = "memory.remember"
            metadata["content"] = text[len("/remember") :].strip()
        elif lowered.startswith("/recall"):
            task_type = "memory.recall"
            metadata["query"] = text[len("/recall") :].strip() or None
        elif lowered.startswith("/forget"):
            task_type = "memory.forget"
            metadata["memory_id"] = text[len("/forget") :].strip()
        elif lowered.startswith("/voice test"):
            task_type = "voice.test"
            metadata["text"] = text[len("/voice test") :].strip()
        elif lowered.startswith("/voice stt"):
            task_type = "voice.stt"
            metadata["path"] = text[len("/voice stt") :].strip()
        elif lowered.startswith("/voice say"):
            task_type = "voice.say"
            metadata["text"] = text[len("/voice say") :].strip()
        elif lowered.startswith("/voice record"):
            task_type = "voice.record"
            metadata["seconds"] = text[len("/voice record") :].strip()
        elif lowered.startswith("/system"):
            task_type = "system.placeholder"
            metadata["command"] = text[len("/system") :].strip()
        elif lowered.startswith("/security"):
            task_type = "security.check"
            metadata["command"] = text[len("/security") :].strip()
        elif lowered.startswith("/plugin"):
            task_type = "plugin.command"
            metadata["command"] = text[len("/plugin") :].strip()
        elif lowered.startswith("/web"):
            task_type = "plugin.command"
            metadata["command"] = text[len("/web") :].strip()

        return task.model_copy(update={"task_type": task_type, "metadata": metadata})

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type == "chat.message"

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        prompt = task.input_text
        memory_metadata = {"used": False, "nodes": []}
        if context.memory_recall_service is not None:
            recall = context.memory_recall_service.recall(task.input_text)
            prompt = context.memory_recall_service.inject_context(task.input_text, recall)
            memory_metadata = recall.metadata()
        response = await context.llm_service.generate_response(
            prompt,
            context.session,
            context={"source": task.source, "task_id": task.task_id, "memory": memory_metadata},
        )
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=True,
            output_text=response,
            data={"task_type": task.task_type, "memory": memory_metadata},
        )
