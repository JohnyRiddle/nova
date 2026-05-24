from nova_core.agents import AgentRegistry, AgentTask, BaseAgent


class EchoAgent(BaseAgent):
    name: str = "echo"

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type == "echo"


def test_agent_registry_registers_agent() -> None:
    registry = AgentRegistry()
    agent = EchoAgent()

    registry.register(agent)

    assert registry.get("echo") is agent
    assert registry.get(str(agent.agent_id)) is agent


def test_disabled_agent_is_not_selected() -> None:
    import asyncio

    registry = AgentRegistry()
    registry.register(EchoAgent(enabled=False))
    task = AgentTask(task_type="echo", input_text="hello", source="test", session_id="s")

    assert registry.list_enabled() == []
    assert asyncio.run(registry.find_capable(task)) is None
