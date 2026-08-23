"""Local-first internal agent orchestration."""

from __future__ import annotations

from pydantic import BaseModel, Field

from nova_core.agents.manifest import AgentManifest
from nova_core.agents.registry import AgentRegistry
from nova_core.agents.task_classifier import TaskClassification, TaskClassifier
from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings
from nova_core.identity import SessionIdentity
from nova_core.llm import LLMService
from nova_core.llm.router import ModelRouter, RoutingDecision
from nova_core.permissions import Capability, PermissionDecision, PermissionEngine
from nova_core.security import RiskLevel
from nova_core.security.trust_levels import TrustLevel
from nova_core.tasks import TaskExecutor, TaskPlanner, TaskResult


class OrchestrationResult(BaseModel):
    success: bool
    output_text: str
    classification: TaskClassification
    routing: RoutingDecision
    agent: str
    provider: str
    permission_decision: str | None = None
    data: dict = Field(default_factory=dict)
    error: str | None = None


class AgentOrchestrator:
    def __init__(
        self,
        *,
        settings: AppSettings,
        registry: AgentRegistry | None = None,
        classifier: TaskClassifier | None = None,
        router: ModelRouter | None = None,
        permission_engine: PermissionEngine | None = None,
        llm_service: LLMService | None = None,
        memory_service: object | None = None,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self.settings = settings
        self.registry = registry or AgentRegistry()
        if not self.registry.list_agents():
            self.registry.register_default_agents()
        self.classifier = classifier or TaskClassifier()
        self.router = router or ModelRouter(settings)
        self.permission_engine = permission_engine
        self.llm_service = llm_service
        self.memory_service = memory_service
        self.audit_logger = audit_logger
        self.task_planner = TaskPlanner(self.classifier)
        self.task_executor = TaskExecutor(
            orchestrator=self,
            audit_logger=audit_logger,
            stop_on_failure=settings.tasks.stop_on_failure,
        )

    async def orchestrate(
        self,
        user_input: str,
        *,
        session: SessionIdentity | None = None,
        source: str = "orchestrator",
    ) -> OrchestrationResult:
        classification = self.classifier.classify(user_input)
        agent = self._select_agent(classification)
        routing = self.router.route(
            task_type=self._router_task_type(classification.task_type),
            privacy_level=classification.privacy_level,
            risk_level=classification.risk_level,
            agent=agent.name if agent else None,
        )

        if routing.decision == "deny":
            result = OrchestrationResult(
                success=False,
                output_text="Task denied by local routing policy.",
                classification=classification,
                routing=routing,
                agent=routing.agent,
                provider=routing.provider,
                error="denied",
            )
            self._audit("orchestration_denied", result, source)
            return result

        permission = self._check_permission(agent, classification, routing, session)
        if permission is PermissionDecision.DENY:
            result = OrchestrationResult(
                success=False,
                output_text="Task denied by permission policy.",
                classification=classification,
                routing=routing,
                agent=agent.name if agent else routing.agent,
                provider=routing.provider,
                permission_decision=permission.value,
                error="permission_denied",
            )
            self._audit("orchestration_denied", result, source)
            return result
        if permission is PermissionDecision.REQUIRE_CONFIRMATION or routing.requires_confirmation:
            result = OrchestrationResult(
                success=False,
                output_text="Task requires confirmation before execution.",
                classification=classification,
                routing=routing,
                agent=agent.name if agent else routing.agent,
                provider=routing.provider,
                permission_decision=(permission.value if permission else PermissionDecision.REQUIRE_CONFIRMATION.value),
                error="confirmation_required",
            )
            self._audit("orchestration_requires_confirmation", result, source)
            return result

        output = await self._generate(user_input, classification, routing, agent, session)
        result = OrchestrationResult(
            success=True,
            output_text=output,
            classification=classification,
            routing=routing,
            agent=agent.name if agent else routing.agent,
            provider=routing.provider,
            permission_decision=permission.value if permission else None,
            data={"local_first": True, "agent_enabled": bool(agent and agent.enabled)},
        )
        self._audit("orchestration_completed", result, source)
        return result

    async def orchestrate_graph(
        self,
        user_input: str,
        *,
        session: SessionIdentity | None = None,
        source: str = "task_graph",
    ) -> TaskResult:
        if not self.settings.tasks.task_graph_enabled:
            direct = await self.orchestrate(user_input, session=session, source=source)
            return TaskResult(
                graph_id="direct_orchestration",
                status="completed" if direct.success else "failed",
                results={"output": direct.output_text, "data": direct.data},
                errors=[direct.error] if direct.error else [],
                summary=direct.output_text,
                metadata={"task_graph_enabled": False, "agent": direct.agent, "provider": direct.provider},
            )
        classification = self.classifier.classify(user_input)
        graph = self.task_planner.plan(user_input, classification)
        return await self.task_executor.execute(graph, session=session, source=source)

    def _select_agent(self, classification: TaskClassification) -> AgentManifest | None:
        for capability in classification.capabilities:
            matches = self.registry.find_by_capability(capability)
            if matches:
                return matches[0]
        default = self.registry.get(getattr(self.settings.agents, "default_agent", "general_agent"))
        return default if isinstance(default, AgentManifest) else None

    def _check_permission(
        self,
        agent: AgentManifest | None,
        classification: TaskClassification,
        routing: RoutingDecision,
        session: SessionIdentity | None,
    ) -> PermissionDecision | None:
        if self.permission_engine is None:
            return None
        if not (agent and agent.requires_permissions) and routing.decision != "require_confirmation":
            return None

        capability = self._permission_capability(classification, routing)
        return self.permission_engine.check(
            actor_id=agent.name if agent else routing.agent,
            trust_level=session.trust_level if session else TrustLevel.LIMITED,
            capability=capability,
            risk_level=self._risk_level(classification.risk_level),
            target=routing.provider,
            context={"task_type": classification.task_type, "routing_decision": routing.decision},
            agent_capabilities={capability},
        )

    async def _generate(
        self,
        user_input: str,
        classification: TaskClassification,
        routing: RoutingDecision,
        agent: AgentManifest | None,
        session: SessionIdentity | None,
    ) -> str:
        if classification.task_type == "memory" and self.memory_service is not None:
            return "NOVA memory task routed to local MemoryService."
        if self.llm_service is not None and session is not None and routing.provider in {"local", "local_coder", "local_rag"}:
            return await self.llm_service.generate_response(
                user_input,
                session,
                context={
                    "task_type": classification.task_type,
                    "agent": agent.name if agent else routing.agent,
                    "provider": routing.provider,
                },
            )
        return f"NOVA orchestration mock: {agent.name if agent else routing.agent} via {routing.provider}"

    def _audit(self, action: str, result: OrchestrationResult, source: str) -> None:
        if self.audit_logger is None:
            return
        self.audit_logger.log(
            AuditRecord(
                actor_id=result.agent,
                action=action,
                risk_level=self._risk_level(result.classification.risk_level),
                decision=AuditDecision.EXECUTED if result.success else AuditDecision.DENY,
                details={
                    "source": source,
                    "task_type": result.classification.task_type,
                    "provider": result.provider,
                    "routing_decision": result.routing.decision,
                    "permission_decision": result.permission_decision,
                },
            )
        )

    def _permission_capability(self, classification: TaskClassification, routing: RoutingDecision) -> Capability:
        if routing.provider == "openai":
            return Capability.LLM_CLOUD_GENERATE
        if classification.task_type == "memory":
            return Capability.MEMORY_READ
        if classification.task_type == "file_analysis":
            return Capability.TOOL_READ_FILE
        if classification.task_type == "voice":
            return Capability.VOICE_TRANSCRIBE
        return Capability.LLM_LOCAL_GENERATE

    def _risk_level(self, risk: str) -> RiskLevel:
        normalized = risk.strip().upper()
        if normalized in RiskLevel.__members__:
            return RiskLevel[normalized]
        for level in RiskLevel:
            if level.value == normalized:
                return level
        return RiskLevel.LOW

    def _router_task_type(self, task_type: str) -> str:
        if task_type == "chat":
            return "simple_chat"
        if task_type == "code":
            return "code_task"
        if task_type == "memory":
            return "private_memory_task"
        if task_type == "research":
            return "external_research"
        return task_type
