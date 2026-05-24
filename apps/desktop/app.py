"""PySide6 desktop application composition for NOVA."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass

from PySide6.QtWidgets import QApplication

from apps.desktop.client import DesktopRuntimeClient, create_desktop_runtime_client
from apps.desktop.tray import TrayController
from apps.desktop.window import MainWindow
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
from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings, load_settings
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import DeviceIdentityStore, Session, SessionManager
from nova_core.llm import LLMService
from nova_core.memory import MemoryGovernance, MemoryService, MemoryStore
from nova_core.permissions import Capability, PermissionDecision, PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.plugins import PluginLoader, PluginRegistry, PluginRuntime
from nova_core.security import RiskLevel
from nova_core.system import SafeCommandExecutor, load_commands_from_settings
from nova_core.voice import VoicePipeline, VoiceState, create_microphone_recorder, create_stt_provider, create_tts_provider


@dataclass
class DesktopRuntime:
    settings: AppSettings
    session: Session
    event_bus: EventBus
    audit_logger: AuditLogger
    permission_engine: PermissionEngine
    llm_service: LLMService
    memory_service: MemoryService
    voice_state: VoiceState
    voice_pipeline: VoicePipeline
    system_executor: SafeCommandExecutor
    agent_runtime: AgentRuntime
    actor_id: str
    device_id: str
    plugin_runtime: PluginRuntime | None = None
    microphone_recorder: object | None = None
    runtime_client: DesktopRuntimeClient | None = None

    def publish(self, event_type: EventType | str, payload: dict | None = None) -> None:
        asyncio.run(
            self.event_bus.publish(
                BaseEvent(source="desktop", event_type=event_type, payload=payload or {})
            )
        )

    def audit(
        self,
        *,
        action: str,
        decision: AuditDecision = AuditDecision.CREATED,
        risk_level: RiskLevel = RiskLevel.LOW,
        details: dict | None = None,
    ) -> None:
        self.audit_logger.log(
            AuditRecord(
                session_id=self.session.session_id,
                actor_id=self.actor_id,
                device_id=self.session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details or {},
            )
        )

    async def _send_message_in_process(self, message: str) -> str:
        self.audit(action="gui.message.sent", details={"message_length": len(message)})
        await self.event_bus.publish(
            BaseEvent(
                source="desktop",
                event_type="GUI_MESSAGE_SENT",
                payload={"message_length": len(message)},
            )
        )
        task = AgentTask(
            task_type="chat.message",
            input_text=message,
            source="desktop",
            session_id=str(self.session.session_id),
            metadata={},
        )
        result = await self.agent_runtime.dispatch(task)
        return result.output_text

    async def send_message(self, message: str) -> str:
        if self.runtime_client is None:
            self.runtime_client = create_desktop_runtime_client(self.settings, self)
        response = await self.runtime_client.send_message(message)
        return response.text

    async def get_runtime_client_status(self):
        if self.runtime_client is None:
            self.runtime_client = create_desktop_runtime_client(self.settings, self)
        return await self.runtime_client.get_status()

    def set_voice_enabled(self, enabled: bool) -> bool:
        if enabled:
            self.voice_state.enable()
        else:
            self.voice_state.disable()
        return self.voice_state.enabled

    def run_test_command_check(self) -> PermissionDecision:
        self.publish(EventType.COMMAND_REQUESTED, {"command": "phase2.test_command"})
        result = self.permission_engine.evaluate(
            actor_id=self.actor_id,
            trust_level=self.session.trust_level,
            capability=Capability.SYSTEM_RUN_COMMAND,
            target="phase2.test_command",
            context={"source": "desktop_gui"},
            agent_capabilities={Capability.SYSTEM_RUN_COMMAND},
        )
        self.publish(
            EventType.PERMISSION_CHECKED,
            {
                "capability": result.request.capability,
                "decision": result.decision,
                "risk": result.risk.level,
            },
        )
        if result.decision is PermissionDecision.ALLOW:
            self.publish(EventType.COMMAND_EXECUTED, {"command": "phase2.test_command"})
        else:
            self.publish(
                EventType.COMMAND_DENIED,
                {"command": "phase2.test_command", "decision": result.decision},
            )
        return result.decision


class NovaDesktopApp:
    """Owns QApplication and NOVA desktop runtime services."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.qt_app = QApplication.instance() or QApplication(sys.argv)
        self.qt_app.setApplicationName("NOVA")

        self.runtime = self._build_runtime(settings or load_settings())
        self.window = MainWindow(self.runtime)
        self.tray = TrayController(self.window)
        self.tray.show()

    def run(self) -> int:
        self.runtime.audit(action="gui.app.started")
        self.runtime.publish(EventType.APP_STARTED, {"surface": "desktop"})
        self.window.show()
        return self.qt_app.exec()

    def _build_runtime(self, settings: AppSettings) -> DesktopRuntime:
        device = DeviceIdentityStore(settings.identity.device_id_path).load_or_create()
        session = SessionManager().start_session(device)
        audit_logger = AuditLogger(settings.audit.log_path, enabled=settings.audit.enabled)
        permission_engine = PermissionEngine(audit_logger)
        event_bus = EventBus()
        llm_service = LLMService(
            settings=settings,
            permission_engine=permission_engine,
            audit_logger=audit_logger,
            event_bus=event_bus,
        )
        memory_service = MemoryService(
            store=MemoryStore(settings.memory.storage_path),
            governance=MemoryGovernance(
                max_item_length=settings.memory.max_item_length,
                require_confirmation_for_write=settings.memory.require_confirmation_for_write,
                require_confirmation_for_sensitive=settings.memory.require_confirmation_for_sensitive,
            ),
            permission_engine=permission_engine,
            audit_logger=audit_logger,
            event_bus=event_bus,
            confirmation_provider=StaticConfirmationProvider(approved=True),
            enabled=settings.memory.enabled,
        )
        voice_state = VoiceState(
            enabled=settings.voice.enabled,
            wake_word_enabled=settings.voice.wake_word_enabled,
            input_mode=settings.voice.input_mode,
            output_enabled=settings.voice.output_enabled,
            event_bus=event_bus,
            audit_logger=audit_logger,
            session=session,
        )
        stt_provider = create_stt_provider(settings)
        tts_provider = create_tts_provider(settings)
        microphone_recorder = create_microphone_recorder(settings)
        voice_pipeline = VoicePipeline(
            state=voice_state,
            stt_provider=stt_provider,
            tts_provider=tts_provider,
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
        plugin_loader = PluginLoader(
            settings=settings,
            registry=plugin_registry,
            event_bus=event_bus,
            audit_logger=audit_logger,
        )
        if settings.plugins.enabled:
            plugin_loader.discover_and_load()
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
        agent_context = AgentContext(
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
            microphone_recorder=microphone_recorder,
            confirmation_flow=None,
        )
        registry = AgentRegistry(event_bus=event_bus, audit_logger=audit_logger)
        planner = PlannerAgent(enabled="planner" in settings.agents.enabled_agents)
        agents = [
            planner,
            MemoryAgent(enabled="memory" in settings.agents.enabled_agents),
            VoiceAgent(enabled="voice" in settings.agents.enabled_agents),
            SecurityAgent(enabled="security" in settings.agents.enabled_agents),
            SystemAgent(enabled="system" in settings.agents.enabled_agents),
            PluginAgent(enabled="plugin" in settings.agents.enabled_agents),
        ]
        for agent in agents:
            registry.register(agent)
        agent_runtime = AgentRuntime(registry=registry, planner=planner, context=agent_context)
        runtime = DesktopRuntime(
            settings=settings,
            session=session,
            event_bus=event_bus,
            audit_logger=audit_logger,
            permission_engine=permission_engine,
            llm_service=llm_service,
            memory_service=memory_service,
            voice_state=voice_state,
            voice_pipeline=voice_pipeline,
            microphone_recorder=microphone_recorder,
            system_executor=system_executor,
            plugin_runtime=plugin_runtime,
            agent_runtime=agent_runtime,
            actor_id=str(session.user_id),
            device_id=str(device.device_id),
        )
        runtime.runtime_client = create_desktop_runtime_client(settings, runtime)
        return runtime
