import asyncio

from nova_core.agents import AgentTask, BaseAgent
from nova_core.agents.manifest import AgentManifest
from nova_core.agents.registry import AgentRegistry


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
    registry = AgentRegistry()
    registry.register(EchoAgent(enabled=False))
    task = AgentTask(task_type="echo", input_text="hello", source="test", session_id="s")

    assert registry.list_enabled() == []
    assert asyncio.run(registry.find_capable(task)) is None


def test_registry_registers_and_gets_agent_manifest() -> None:
    registry = AgentRegistry()
    manifest = AgentManifest(
        name="sample_agent",
        description="Sample agent.",
        capabilities={"chat"},
    )

    registry.register(manifest)

    assert registry.get("sample_agent") == manifest
    assert registry.get("SAMPLE_AGENT") == manifest


def test_registry_lists_enabled_manifest_agents_only() -> None:
    registry = AgentRegistry()
    registry.register(AgentManifest(name="enabled_agent", description="Enabled.", capabilities={"chat"}))
    registry.register(
        AgentManifest(
            name="disabled_agent",
            description="Disabled.",
            capabilities={"chat"},
            enabled=False,
        )
    )

    assert [agent.name for agent in registry.list_agents()] == ["enabled_agent"]


def test_registry_finds_agents_by_capability() -> None:
    registry = AgentRegistry()
    registry.register_default_agents()

    matches = registry.find_by_capability("code_generation")

    assert [agent.name for agent in matches] == ["coder_agent"]
