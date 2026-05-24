import asyncio

from nova_core.agents import AgentContext, AgentRegistry, AgentRuntime, AgentTask, PlannerAgent
from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, LLMSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.memory import MemoryGovernance, MemoryService, MemoryStore
from nova_core.memory_graph import FileMemoryGraphStorage, MemoryGraphService, MemoryRecallService
from nova_core.permissions import PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.voice import DummySTTProvider, DummyTTSProvider, VoicePipeline, VoiceState


def make_memory_recall(tmp_path) -> tuple[MemoryGraphService, MemoryRecallService, AppSettings]:
    settings = AppSettings(
        nova_home=tmp_path,
        llm=LLMSettings(provider="dummy"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    graph = MemoryGraphService(
        FileMemoryGraphStorage(tmp_path / "graph"),
        settings,
    )
    recall = MemoryRecallService(settings=settings, memory_graph_service=graph)
    return graph, recall, settings


def test_memory_recall_finds_relevant_nodes(tmp_path) -> None:
    graph, recall, _ = make_memory_recall(tmp_path)
    node = graph.create_node(type="device", title="NOVA Server", content="2x Xeon E5-2680 v3, 120 GB RAM, no GPU")
    graph.create_node(type="person", title="Ignored Person", content="Should not be included")

    result = recall.recall("What server hardware does NOVA use?")

    assert result.used is True
    assert result.nodes[0].id == node.id
    assert "[device] NOVA Server" in result.context_block
    assert all(item.type != "person" for item in result.nodes)


def test_memory_recall_ignores_archived_and_short_queries(tmp_path) -> None:
    graph, recall, settings = make_memory_recall(tmp_path)
    node = graph.create_node(type="project", title="NOVA", content="Local AI OS")
    graph.delete_node(node.id)

    assert recall.recall("NOVA").used is False
    settings.memory_recall.min_query_chars = 10
    assert recall.recall("NOVA").used is False


def test_memory_recall_context_is_limited(tmp_path) -> None:
    graph, recall, settings = make_memory_recall(tmp_path)
    settings.memory_recall.max_context_chars = 60
    graph.create_node(type="project", title="NOVA", content="x" * 500)

    result = recall.recall("NOVA project")

    assert len(result.context_block) <= 60


def test_agent_runtime_injects_memory_context_into_llm_prompt(tmp_path) -> None:
    graph, recall, settings = make_memory_recall(tmp_path)
    graph.create_node(type="project", title="NOVA", content="NOVA is a local AI operating system project.")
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
    context = AgentContext(
        session=session,
        settings=settings,
        event_bus=event_bus,
        audit_logger=audit_logger,
        permission_engine=permission_engine,
        llm_service=llm_service,
        memory_service=memory_service,
        voice_pipeline=voice_pipeline,
        memory_recall_service=recall,
    )
    registry = AgentRegistry(event_bus=event_bus, audit_logger=audit_logger)
    planner = PlannerAgent()
    registry.register(planner)
    runtime = AgentRuntime(registry=registry, planner=planner, context=context)
    task = AgentTask(task_type="chat.message", input_text="What is NOVA?", source="test", session_id=str(session.session_id))

    result = asyncio.run(runtime.dispatch(task))

    assert result.success is True
    assert "Relevant saved memory:" in result.output_text
    assert result.data["memory"]["used"] is True
    assert result.data["memory"]["nodes"][0]["title"] == "NOVA"
