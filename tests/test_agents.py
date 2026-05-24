import pytest

from nova_core.agents import BaseAgent
from nova_core.permissions import Capability
from nova_core.security import TrustLevel


def test_base_agent_identity_defaults() -> None:
    agent = BaseAgent(name="TestAgent")

    assert agent.enabled is True
    assert agent.trust_level == TrustLevel.LIMITED
    assert agent.capabilities == set()


def test_base_agent_declares_capabilities() -> None:
    agent = BaseAgent(name="TestAgent", capabilities={Capability.WEB_SEARCH})

    assert agent.declares_capability(Capability.WEB_SEARCH)
    assert agent.declares_capability("web.search")
    assert not agent.declares_capability(Capability.SYSTEM_DELETE_FILE)


def test_base_agent_handle_task_is_not_implemented() -> None:
    agent = BaseAgent(name="TestAgent")

    with pytest.raises(NotImplementedError):
        import asyncio

        asyncio.run(agent.handle_task("hello"))
