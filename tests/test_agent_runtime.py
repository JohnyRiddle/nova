import asyncio

import jsonlines

from nova_core.agents import (
    AgentContext,
    AgentRegistry,
    AgentRuntime,
    AgentTask,
    MemoryAgent,
    PlannerAgent,
    PluginAgent,
    SecurityAgent,
    SystemAgent,
    VoiceAgent,
)
from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.memory import MemoryGovernance, MemoryService, MemoryStore
from nova_core.permissions import PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.plugins import PluginLoader, PluginRegistry, PluginRuntime
from nova_core.system import SafeCommandExecutor, load_commands_from_settings
from nova_core.voice import DummySTTProvider, DummyTTSProvider, VoicePipeline, VoiceState


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_runtime(tmp_path):
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    permission_engine = PermissionEngine(audit_logger)
    llm_service = LLMService(
        settings=settings,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    memory_service = MemoryService(
        store=MemoryStore(tmp_path / "memory.json"),
        governance=MemoryGovernance(),
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        confirmation_provider=StaticConfirmationProvider(approved=True),
    )
    voice_state = VoiceState(enabled=True, event_bus=event_bus, audit_logger=audit_logger, session=session)
    voice_pipeline = VoicePipeline(
        state=voice_state,
        stt_provider=DummySTTProvider(),
        tts_provider=DummyTTSProvider(),
        llm_service=llm_service,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    system_executor = SafeCommandExecutor(
        settings=settings,
        registry=load_commands_from_settings(settings),
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        confirmation_provider=StaticConfirmationProvider(approved=True),
    )
    plugin_registry = PluginRegistry(
        capability_registry=permission_engine.registry,
        enabled_plugins=settings.plugins.enabled_plugins,
        disabled_plugins=settings.plugins.disabled_plugins,
    )
    PluginLoader(
        settings=settings,
        registry=plugin_registry,
        event_bus=event_bus,
        audit_logger=audit_logger,
    ).load_plugin("example_echo")
    plugin_runtime = PluginRuntime(
        registry=plugin_registry,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        plugins_enabled=settings.plugins.enabled,
        plugins_path=settings.plugins.plugins_path,
        allow_remote_plugins=settings.plugins.allow_remote_plugins,
        memory_service=memory_service,
        llm_service=llm_service,
        confirmation_provider=StaticConfirmationProvider(approved=True),
    )
    context = AgentContext(
        session=session,
        settings=settings,
        event_bus=event_bus,
        audit_logger=audit_logger,
        permission_engine=permission_engine,
        llm_service=llm_service,
        memory_service=memory_service,
        voice_pipeline=voice_pipeline,
        system_executor=system_executor,
        plugin_runtime=plugin_runtime,
    )
    registry = AgentRegistry(event_bus=event_bus, audit_logger=audit_logger)
    planner = PlannerAgent()
    for agent in [planner, MemoryAgent(), VoiceAgent(), SecurityAgent(), SystemAgent(), PluginAgent()]:
        registry.register(agent)
    runtime = AgentRuntime(registry=registry, planner=planner, context=context)
    return runtime, session, settings


def make_task(text: str, session) -> AgentTask:
    return AgentTask(
        task_type="chat.message",
        input_text=text,
        source="test",
        session_id=str(session.session_id),
    )


def test_agent_runtime_dispatch_successful_chat_task(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("hello", session)))

    assert result.success is True
    assert result.output_text == "NOVA mock response: hello"


def test_agent_runtime_dispatch_memory_task(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/remember NOVA fact", session)))

    assert result.success is True
    assert "Запомнил. ID: memory_" in result.output_text


def test_unknown_task_returns_safe_error(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    runtime.registry = AgentRegistry()

    result = asyncio.run(runtime.dispatch(make_task("/unknown command", session)))

    assert result.success is False
    assert result.error == "AgentNotFoundError"


def test_audit_does_not_contain_full_input_text(tmp_path) -> None:
    runtime, session, settings = make_runtime(tmp_path)

    asyncio.run(runtime.dispatch(make_task("very secret input text", session)))

    records = read_jsonl(settings.audit.log_path)
    assert "very secret input text" not in str(records)
    assert any(record["action"] == "agent_task_completed" for record in records)


def test_security_agent_returns_safe_status(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/security status", session)))

    assert result.success is True
    assert "Session:" in result.output_text
    assert "Audit log:" in result.output_text


def test_system_agent_does_not_execute_shell_commands(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/system status", session)))

    assert result.success is True
    assert "Arbitrary shell disabled: true" in result.output_text
