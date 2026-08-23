from nova_core.config import AppSettings, LLMRoutingSettings, LLMSettings
from nova_core.llm.router import ModelRouter


def test_simple_chat_routes_to_local_provider() -> None:
    decision = ModelRouter().route(task_type="simple_chat")

    assert decision.decision == "allow"
    assert decision.provider == "local"
    assert decision.agent == "general_agent"


def test_code_task_routes_to_local_coder() -> None:
    decision = ModelRouter().route(task_type="code_task")

    assert decision.decision == "allow"
    assert decision.provider == "local_coder"
    assert decision.agent == "coder_agent"


def test_memory_private_task_is_local_only() -> None:
    decision = ModelRouter().route(task_type="private_memory_task", privacy_level="private")

    assert decision.decision == "allow"
    assert decision.provider == "local_only"
    assert decision.local_only is True
    assert decision.cloud_fallback_allowed is False


def test_cloud_fallback_is_disabled_by_default() -> None:
    decision = ModelRouter().route(task_type="external_research")

    assert decision.provider == "local"
    assert decision.cloud_fallback_allowed is False
    assert decision.requires_confirmation is False


def test_cloud_fallback_can_be_enabled_with_confirmation() -> None:
    settings = AppSettings(
        llm=LLMSettings(
            routing=LLMRoutingSettings(
                allow_cloud_fallback=True,
                require_confirmation_for_cloud=True,
            )
        )
    )

    decision = ModelRouter(settings).route(task_type="complex_reasoning")

    assert decision.provider == "local"
    assert decision.cloud_fallback_allowed is True
    assert decision.requires_confirmation is True


def test_high_risk_task_requires_confirmation() -> None:
    decision = ModelRouter().route(task_type="high_risk")

    assert decision.decision == "require_confirmation"
    assert decision.requires_confirmation is True
    assert decision.agent == "security_agent"


def test_unsafe_task_is_denied() -> None:
    decision = ModelRouter().route(task_type="unsafe_task")

    assert decision.decision == "deny"
    assert decision.provider == "none"
