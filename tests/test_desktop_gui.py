import os

import jsonlines
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from apps.desktop.app import DesktopRuntime
from apps.desktop.window import MainWindow
from nova_core.agents import (
    AgentContext,
    AgentRegistry,
    AgentRuntime,
    MemoryAgent,
    PlannerAgent,
    SecurityAgent,
    SystemAgent,
    VoiceAgent,
)
from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, IdentitySettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.memory import MemoryGovernance, MemoryService, MemoryStore
from nova_core.permissions import PermissionDecision, PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.system import SafeCommandExecutor, load_commands_from_settings
from nova_core.voice import DummySTTProvider, DummyTTSProvider, VoicePipeline, VoiceState


def make_runtime(tmp_path) -> DesktopRuntime:
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
    )
    device = DeviceIdentityStore(settings.identity.device_id_path).load_or_create()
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
    voice_state = VoiceState(
        enabled=True,
        event_bus=event_bus,
        audit_logger=audit_logger,
        session=session,
    )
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
    )
    registry = AgentRegistry(event_bus=event_bus, audit_logger=audit_logger)
    planner = PlannerAgent()
    for agent in [planner, MemoryAgent(), VoiceAgent(), SecurityAgent(), SystemAgent()]:
        registry.register(agent)
    agent_runtime = AgentRuntime(registry=registry, planner=planner, context=context)
    return DesktopRuntime(
        settings=settings,
        session=session,
        event_bus=event_bus,
        audit_logger=audit_logger,
        permission_engine=permission_engine,
        llm_service=llm_service,
        memory_service=memory_service,
        voice_state=voice_state,
        voice_pipeline=voice_pipeline,
        system_executor=system_executor,
        agent_runtime=agent_runtime,
        actor_id=str(session.user_id),
        device_id=str(device.device_id),
    )


def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


def read_audit(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def test_window_can_show_dummy_llm_response(tmp_path) -> None:
    qapp()
    runtime = make_runtime(tmp_path)
    window = MainWindow(runtime)

    window.chat_panel.add_user_message("Привет")
    window._handle_response_completed("NOVA mock response: Привет")

    assert "Вы: Привет" in window.chat_panel.toPlainText()
    assert "NOVA mock response: Привет" in window.chat_panel.toPlainText()


def test_test_command_runs_permission_check_and_updates_status(tmp_path) -> None:
    qapp()
    runtime = make_runtime(tmp_path)
    window = MainWindow(runtime)

    window.handle_test_command()

    assert window.status_panel.status_label.text() == "Требуется подтверждение"
    records = read_audit(runtime.settings.audit.log_path)
    assert records[-1]["action"] == "system.run_command"
    assert records[-1]["decision"] == PermissionDecision.REQUIRE_CONFIRMATION


def test_voice_test_handler_uses_agent_runtime(tmp_path) -> None:
    qapp()
    runtime = make_runtime(tmp_path)
    window = MainWindow(runtime)
    captured = {}

    def capture_worker(coroutine_factory):
        captured["response"] = __import__("asyncio").run(coroutine_factory())

    window._start_async_worker = capture_worker
    window.handle_message_submitted("/voice test привет")
    window._handle_response_completed(captured["response"])

    assert "/voice test привет" in window.chat_panel.toPlainText()
    assert "NOVA mock response: привет" in window.chat_panel.toPlainText()


def test_memory_commands_use_agent_runtime(tmp_path) -> None:
    qapp()
    runtime = make_runtime(tmp_path)
    window = MainWindow(runtime)
    captured = []

    def capture_worker(coroutine_factory):
        captured.append(__import__("asyncio").run(coroutine_factory()))

    window._start_async_worker = capture_worker
    window.handle_message_submitted("/remember Я работаю над NOVA")
    window._handle_response_completed(captured[-1])
    memory_id = captured[-1].split("ID: ", 1)[1]

    window.handle_message_submitted("/recall NOVA")
    window._handle_response_completed(captured[-1])

    window.handle_message_submitted(f"/forget {memory_id}")
    window._handle_response_completed(captured[-1])

    text = window.chat_panel.toPlainText()
    assert "Запомнил. ID: memory_" in text
    assert "Я работаю над NOVA" in text
    assert f"Забыл: {memory_id}" in text
