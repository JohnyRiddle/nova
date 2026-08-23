"""Server runtime bootstrap without desktop GUI dependencies."""

from __future__ import annotations

import asyncio
import ipaddress
from dataclasses import dataclass

from nova_core.agents import (
    AgentContext,
    AgentRegistry,
    AgentResult,
    AgentRuntime,
    AgentTask,
    MemoryAgent,
    PlannerAgent,
    PluginAgent,
    SecurityAgent,
    SystemAgent,
    VoiceAgent,
)
from nova_core.agents.orchestrator import AgentOrchestrator
from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.chat import ChatHistoryService
from nova_core.config import AppSettings, load_settings
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import DeviceIdentityStore, Session, SessionManager
from nova_core.llm import LLMService
from nova_core.memory import MemoryGovernance, MemoryPolicy, MemoryService, MemoryStore
from nova_core.memory_graph import MemoryGraphService, MemoryRecallService
from nova_core.permissions import PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.plugins import PluginLoader, PluginRegistry, PluginRuntime
from nova_core.security import RiskLevel
from nova_core.state import BackupManager, PortableState, RecoveryManager, StateIntegrityChecker, StateService, StateStore, build_portable_state
from nova_core.system import SafeCommandExecutor, load_commands_from_settings
from nova_core.tools import ToolRegistry, create_default_tool_registry
from nova_core.voice import VoicePipeline, VoiceState, create_microphone_recorder, create_stt_provider, create_tts_provider
from nova_core.voice.providers import create_runtime_fallback_tts_provider, create_runtime_stt_provider, create_runtime_tts_provider
from nova_core.voice.runtime import VoiceRuntime


class ServerSecurityError(RuntimeError):
    """Raised when server settings would expose NOVA unsafely."""


@dataclass(frozen=True)
class RuntimeNode:
    runtime_id: str
    node_type: str
    mode: str


@dataclass
class ServerRuntime:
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
    agent_orchestrator: AgentOrchestrator | None
    actor_id: str
    device_id: str
    plugin_runtime: PluginRuntime
    microphone_recorder: object | None = None
    portable_state: PortableState | None = None
    tool_registry: ToolRegistry | None = None
    chat_history_service: ChatHistoryService | None = None
    memory_graph_service: MemoryGraphService | None = None
    memory_recall_service: MemoryRecallService | None = None
    voice_runtime: VoiceRuntime | None = None
    state_service: StateService | None = None

    @property
    def node(self) -> RuntimeNode:
        return RuntimeNode(
            runtime_id=self.settings.runtime_api.runtime_id,
            node_type=self.settings.runtime_api.node_type,
            mode=str(self.settings.runtime_api.mode),
        )

    async def dispatch_chat(self, message: str, source: str = "api") -> AgentResult:
        task = AgentTask(
            task_type="chat.message",
            input_text=message,
            source=source or "api",
            session_id=str(self.session.session_id),
            metadata={},
        )
        return await self.agent_runtime.dispatch(task)

    def audit_api(
        self,
        *,
        action: str,
        endpoint: str,
        method: str,
        source: str = "api",
        message_length: int | None = None,
        success: bool | None = None,
        error_category: str | None = None,
        decision: AuditDecision = AuditDecision.CREATED,
    ) -> None:
        details = {
            "source": "runtime_api",
            "endpoint": endpoint,
            "method": method,
            "request_source": source,
            "runtime_id": self.node.runtime_id,
        }
        if message_length is not None:
            details["message_length"] = message_length
        if success is not None:
            details["success"] = success
        if error_category is not None:
            details["error_category"] = error_category
        self.audit_logger.log(
            AuditRecord(
                session_id=self.session.session_id,
                actor_id=str(self.session.user_id),
                device_id=self.session.device_id,
                action=action,
                risk_level=RiskLevel.LOW,
                decision=decision,
                details=details,
            )
        )

    async def publish_api(self, event_type: EventType, payload: dict) -> None:
        await self.event_bus.publish(BaseEvent(source="local_server", event_type=event_type, payload=payload))

    def create_shutdown_snapshot(self) -> None:
        if self.state_service is None or not self.settings.state.shutdown_snapshot:
            return
        try:
            self.state_service.create_snapshot("shutdown")
            self.state_service.cleanup_old_backups()
        except Exception:
            return


def validate_runtime_api_settings(settings: AppSettings) -> None:
    api = settings.runtime_api
    host = api.host.strip().lower()
    if api.allow_remote:
        raise ServerSecurityError("Remote Runtime API is out of scope for this MVP.")
    if host == "127.0.0.1":
        return
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ServerSecurityError("Runtime API host must be 127.0.0.1 in this MVP.") from exc
    if str(ip) != "127.0.0.1":
        raise ServerSecurityError("Runtime API binds only to 127.0.0.1 in this MVP.")


def validate_local_server_settings(settings: AppSettings) -> None:
    validate_runtime_api_settings(settings)


def build_server_runtime(settings: AppSettings | None = None) -> ServerRuntime:
    settings = settings or load_settings()
    validate_runtime_api_settings(settings)
    portable_state = build_portable_state(settings)

    device = DeviceIdentityStore(settings.identity.device_id_path).load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path, enabled=settings.audit.enabled)
    permission_engine = PermissionEngine(audit_logger)
    event_bus = EventBus()
    chat_history_service = ChatHistoryService.from_settings(settings)
    memory_graph_service = MemoryGraphService.from_settings(settings)
    memory_recall_service = MemoryRecallService(settings=settings, memory_graph_service=memory_graph_service)
    llm_service = LLMService(
        settings=settings,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    memory_service = MemoryService(
        store=MemoryStore(settings.memory.storage_path),
        policy=MemoryPolicy(
            local_only_by_default=settings.memory.local_only_by_default,
            allow_cloud_memory_context=settings.memory.allow_cloud_memory_context,
        ),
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
        audit_reads=settings.memory.audit_reads,
        audit_writes=settings.memory.audit_writes,
        default_privacy_level=settings.memory.default_privacy_level,
        default_retention_policy=settings.memory.default_retention_policy,
    )
    state_service = _build_state_service(settings, portable_state, audit_logger, memory_service)
    if state_service is not None and settings.state.startup_snapshot:
        try:
            state_service.create_snapshot("startup")
            state_service.cleanup_old_backups()
        except Exception:
            state_service = None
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
    voice_runtime = VoiceRuntime(
        settings=settings,
        stt_provider=create_runtime_stt_provider(settings),
        tts_provider=create_runtime_tts_provider(settings),
        fallback_tts_provider=create_runtime_fallback_tts_provider(settings)
        if settings.voice_runtime.tts_fallback_enabled
        else None,
        event_bus=event_bus,
        audit_logger=audit_logger,
        session_id=str(session.session_id),
        actor_id=str(session.user_id),
        device_id=str(device.device_id),
    )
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
    tool_registry = create_default_tool_registry()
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
        memory_recall_service=memory_recall_service,
    )
    registry = AgentRegistry(event_bus=event_bus, audit_logger=audit_logger)
    planner = PlannerAgent(enabled="planner" in settings.agents.enabled_agents)
    for agent in [
        planner,
        MemoryAgent(enabled="memory" in settings.agents.enabled_agents),
        VoiceAgent(enabled="voice" in settings.agents.enabled_agents),
        SecurityAgent(enabled="security" in settings.agents.enabled_agents),
        SystemAgent(enabled="system" in settings.agents.enabled_agents),
        PluginAgent(enabled="plugin" in settings.agents.enabled_agents),
    ]:
        registry.register(agent)
    agent_runtime = AgentRuntime(registry=registry, planner=planner, context=agent_context)
    agent_orchestrator = (
        AgentOrchestrator(
            settings=settings,
            registry=registry,
            permission_engine=permission_engine,
            llm_service=llm_service,
            memory_service=memory_service,
            audit_logger=audit_logger,
        )
        if settings.agents.orchestration_enabled
        else None
    )
    return ServerRuntime(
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
        plugin_runtime=plugin_runtime,
        microphone_recorder=microphone_recorder,
        portable_state=portable_state,
        tool_registry=tool_registry,
        chat_history_service=chat_history_service,
        memory_graph_service=memory_graph_service,
        memory_recall_service=memory_recall_service,
        voice_runtime=voice_runtime,
        state_service=state_service,
        agent_runtime=agent_runtime,
        agent_orchestrator=agent_orchestrator,
        actor_id=str(session.user_id),
        device_id=str(device.device_id),
    )


def _build_state_service(
    settings: AppSettings,
    portable_state: PortableState,
    audit_logger: AuditLogger,
    memory_service: MemoryService,
) -> StateService | None:
    if not settings.state.enabled:
        return None
    try:
        state_dir = portable_state.nova_home / "state"
        checker = StateIntegrityChecker(state_dir / "snapshots")
        store = StateStore(state_dir, integrity_checker=checker, atomic_writes=settings.state.atomic_writes)
        runtime_context = {
            "runtime_version": "phase-38",
            "memory_summary": {"enabled": settings.memory.enabled, "backend": settings.memory.storage_backend},
            "active_tasks": [],
            "config_summary": {
                "profile": settings.profile,
                "runtime_id": settings.runtime_api.runtime_id,
                "state_enabled": settings.state.enabled,
            },
            "metadata": {"local_only": True},
        }
        backup_manager = BackupManager(store)
        recovery_manager = RecoveryManager(store, memory_path=settings.memory.storage_path)
        service = StateService(
            store=store,
            backup_manager=backup_manager,
            recovery_manager=recovery_manager,
            integrity_checker=checker,
            audit_logger=audit_logger,
            runtime_context=runtime_context,
            enabled=settings.state.enabled,
            max_backups=settings.state.max_backups,
        )
        service.backup_manager.snapshot_factory = service._build_snapshot
        return service
    except Exception:
        return None


def publish_server_started(runtime: ServerRuntime) -> None:
    asyncio.run(
        runtime.event_bus.publish(
            BaseEvent(
                source="local_server",
                event_type=EventType.SERVER_STARTED,
                payload={
                    "runtime_id": runtime.node.runtime_id,
                    "node_type": runtime.node.node_type,
                    "mode": runtime.node.mode,
                    "host": runtime.settings.runtime_api.host,
                    "port": runtime.settings.runtime_api.port,
                    "api_prefix": runtime.settings.runtime_api.api_prefix,
                    "allow_remote": runtime.settings.runtime_api.allow_remote,
                },
            )
        )
    )
