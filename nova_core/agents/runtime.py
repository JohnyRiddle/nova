"""Agent runtime dispatcher."""

from __future__ import annotations

from nova_core.agents.errors import AgentNotFoundError
from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.agents.planner_agent import PlannerAgent
from nova_core.agents.registry import AgentRegistry
from nova_core.audit import AuditDecision, AuditRecord
from nova_core.events import BaseEvent, EventType
from nova_core.security import RiskLevel


SAFE_AGENT_ERROR_MESSAGE = "NOVA не смогла обработать задачу агентом."


class AgentRuntime:
    def __init__(
        self,
        *,
        registry: AgentRegistry,
        planner: PlannerAgent,
        context: AgentContext,
    ) -> None:
        self.registry = registry
        self.planner = planner
        self.context = context

    async def dispatch(self, task: AgentTask, context: AgentContext | None = None) -> AgentResult:
        ctx = context or self.context
        self._audit(ctx, "agent_task_received", task, AuditDecision.CREATED, RiskLevel.LOW)
        await self._publish(ctx, EventType.AGENT_TASK_RECEIVED, self._task_details(task))

        try:
            routed = self.planner.route(task)
            self._audit(
                ctx,
                "planner_route_selected",
                routed,
                AuditDecision.CREATED,
                RiskLevel.LOW,
                {"route": routed.task_type},
            )
            await self._publish(
                ctx,
                EventType.PLANNER_ROUTE_SELECTED,
                {**self._task_details(routed), "route": routed.task_type},
            )

            agent = await self.registry.find_capable(routed)
            if agent is None:
                raise AgentNotFoundError(f"No enabled agent can handle {routed.task_type}.")

            selected = {**self._task_details(routed), "selected_agent": agent.name}
            self._audit(ctx, "agent_selected", routed, AuditDecision.CREATED, RiskLevel.LOW, selected)
            await self._publish(ctx, EventType.AGENT_SELECTED, selected)
            await self._publish(ctx, EventType.AGENT_TASK_STARTED, selected)

            result = await agent.handle(routed, ctx)
            details = {
                **self._task_details(routed),
                "selected_agent": agent.name,
                "success": result.success,
                "error": result.error,
            }
            self._audit(
                ctx,
                "agent_task_completed" if result.success else "agent_task_failed",
                routed,
                AuditDecision.EXECUTED if result.success else AuditDecision.DENY,
                RiskLevel.LOW,
                details,
            )
            await self._publish(
                ctx,
                EventType.AGENT_TASK_COMPLETED if result.success else EventType.AGENT_TASK_FAILED,
                details,
            )
            return result
        except Exception as exc:
            details = {**self._task_details(task), "error_category": exc.__class__.__name__}
            self._audit(ctx, "agent_task_failed", task, AuditDecision.DENY, RiskLevel.MEDIUM, details)
            await self._publish(ctx, EventType.AGENT_TASK_FAILED, details)
            return AgentResult(
                task_id=task.task_id,
                agent_id="agent_runtime",
                success=False,
                output_text=SAFE_AGENT_ERROR_MESSAGE,
                data=details,
                error=exc.__class__.__name__,
            )

    def _task_details(self, task: AgentTask) -> dict:
        return {
            "task_id": task.task_id,
            "task_type": task.task_type,
            "input_length": len(task.input_text),
            "source": task.source,
        }

    def _audit(
        self,
        ctx: AgentContext,
        action: str,
        task: AgentTask,
        decision: AuditDecision,
        risk_level: RiskLevel,
        extra: dict | None = None,
    ) -> None:
        ctx.audit_logger.log(
            AuditRecord(
                session_id=ctx.session.session_id,
                actor_id=str(ctx.session.user_id),
                device_id=ctx.session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details={**self._task_details(task), **(extra or {})},
            )
        )

    async def _publish(self, ctx: AgentContext, event_type: EventType, payload: dict) -> None:
        await ctx.event_bus.publish(BaseEvent(source="agent_runtime", event_type=event_type, payload=payload))
