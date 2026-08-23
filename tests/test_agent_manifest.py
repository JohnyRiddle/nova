from nova_core.agents.manifest import AgentManifest, get_default_agents


def test_agent_manifest_describes_internal_agent() -> None:
    manifest = AgentManifest(
        name="example_agent",
        description="Example deterministic agent.",
        capabilities={"chat"},
        provider="local",
    )

    assert manifest.name == "example_agent"
    assert manifest.enabled is True
    assert manifest.local_only is True
    assert "chat" in manifest.capabilities


def test_default_agents_include_required_internal_agents() -> None:
    agents = {agent.name: agent for agent in get_default_agents()}

    assert {"general_agent", "coder_agent", "memory_agent", "research_agent", "file_agent", "voice_agent", "security_agent"} <= set(agents)
    assert agents["memory_agent"].local_only is True
    assert agents["research_agent"].local_only is False
