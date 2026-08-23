"""Sequential deterministic task graph executor."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from typing import Any

from nova_core.audit import AuditDecision, AuditRecord
from nova_core.identity import SessionIdentity
from nova_core.security import RiskLevel
from nova_core.tasks.graph import TaskGraph, TaskNode
from nova_core.tasks.result import TaskNodeResult, TaskResult

TaskNodeHandler = Callable[[TaskNode, dict[str, Any]], TaskNodeResult | Awaitable[TaskNodeResult]]


class TaskExecutor:
    """Execute ready graph nodes one at a time in deterministic order."""

    def __init__(
        self,
        *,
        orchestrator: Any | None = None,
        audit_logger: Any | None = None,
        stop_on_failure: bool = True,
        handler: TaskNodeHandler | None = None,
    ) -> None:
        self.orchestrator = orchestrator
        self.audit_logger = audit_logger
        self.stop_on_failure = stop_on_failure
        self.handler = handler

    async def execute(
        self,
        graph: TaskGraph,
        *,
        session: SessionIdentity | None = None,
        source: str = "task_graph",
    ) -> TaskResult:
        try:
            graph.validate()
        except Exception as exc:
            return TaskResult(
                graph_id=graph.id,
                status="failed",
                errors=[str(exc)],
                summary="Task graph could not be executed.",
                results={},
                metadata={"error_category": exc.__class__.__name__},
                goal=graph.original_request,
            )

        context: dict[str, Any] = {"request": graph.original_request, "outputs": {}}
        node_results: list[TaskNodeResult] = []

        while not graph.is_completed():
            ready_nodes = graph.get_ready_nodes()
            if not ready_nodes:
                blocked = self._mark_blocked_nodes(graph)
                status = "partial" if node_results else "blocked"
                errors = [node.error for node in graph.nodes if node.error]
                if blocked and not errors:
                    errors.append("No executable task nodes are ready.")
                return self._result(graph, status, node_results, context, errors)

            for node in ready_nodes:
                graph.mark_running(node.id)
                self._audit("task_node_started", graph, node, source)
                try:
                    node_result = await self._execute_node(node, context, session=session, source=source)
                except Exception as exc:
                    node_result = TaskNodeResult(
                        node_id=node.id,
                        task_type=node.task_type,
                        agent=node.agent,
                        success=False,
                        output_text="Task node failed safely.",
                        data={},
                        error=str(exc),
                    )

                node_results.append(node_result)
                if node_result.success:
                    output_data = self._node_output(node, node_result)
                    graph.mark_completed(node.id, output_data)
                    context["outputs"][node.id] = output_data
                    if node.output_key:
                        context["outputs"][node.output_key] = output_data.get("output", output_data)
                    self._audit("task_node_completed", graph, node, source)
                    continue

                graph.mark_failed(node.id, node_result.error or "node_failed")
                self._audit("task_node_failed", graph, node, source, error=node_result.error)
                if self.stop_on_failure:
                    self._mark_dependents_blocked(graph, node.id)
                    status = "failed" if len(node_results) == 1 else "partial"
                    return self._result(graph, status, node_results, context, [node_result.error or "node_failed"])

        return self._result(graph, "completed", node_results, context, [])

    async def _execute_node(
        self,
        node: TaskNode,
        context: dict[str, Any],
        *,
        session: SessionIdentity | None,
        source: str,
    ) -> TaskNodeResult:
        if self.handler is not None:
            handled = self.handler(node, context)
            if inspect.isawaitable(handled):
                return await handled
            return handled

        if self.orchestrator is not None:
            result = self.orchestrator.orchestrate(self._node_prompt(node, context), session=session, source=source)
            if inspect.isawaitable(result):
                result = await result
            success = bool(getattr(result, "success", False))
            output_text = getattr(result, "output_text", "")
            return TaskNodeResult(
                node_id=node.id,
                task_type=node.task_type,
                agent=getattr(result, "agent", node.agent),
                success=success,
                output_text=output_text,
                data={
                    "output": output_text,
                    "routing": _model_dump(getattr(result, "routing", None)),
                    "classification": _model_dump(getattr(result, "classification", None)),
                },
                error=getattr(result, "error", None),
            )

        output = {
            "node_id": node.id,
            "status": "completed",
            "message": "Executed locally without orchestrator",
        }
        return TaskNodeResult(
            node_id=node.id,
            task_type=node.task_type,
            agent=node.agent,
            success=True,
            output_text=output["message"],
            data={"output": output},
        )

    def _node_prompt(self, node: TaskNode, context: dict[str, Any]) -> str:
        dependency_inputs = {
            dependency: context["outputs"].get(dependency)
            for dependency in node.dependencies
        }
        return (
            f"Goal: {context['request']}\n"
            f"Step: {node.id}\n"
            f"Task type: {node.task_type}\n"
            f"Instruction: {node.description}\n"
            f"Inputs: {dependency_inputs}"
        )

    def _node_output(self, node: TaskNode, result: TaskNodeResult) -> dict:
        if isinstance(result.data.get("output"), dict):
            return dict(result.data["output"])
        return {
            "node_id": node.id,
            "status": "completed",
            "message": result.output_text,
            "output": result.data.get("output", result.output_text),
        }

    def _result(
        self,
        graph: TaskGraph,
        status: str,
        node_results: list[TaskNodeResult],
        context: dict[str, Any],
        errors: list[str],
    ) -> TaskResult:
        last_output = node_results[-1].output_text if node_results else ""
        return TaskResult(
            graph_id=graph.id,
            status=status,
            results={"outputs": context["outputs"], "nodes": {node.id: node.output_data for node in graph.nodes}},
            errors=[error for error in errors if error],
            summary=last_output or _summary_for_status(status),
            metadata={"executed_nodes": [result.node_id for result in node_results]},
            node_results=node_results,
            goal=graph.original_request,
        )

    def _mark_dependents_blocked(self, graph: TaskGraph, failed_node_id: str) -> None:
        for node in graph.nodes:
            if node.status in {"pending", "ready"} and failed_node_id in node.dependencies:
                node.status = "blocked"
                node.error = f"Dependency failed: {failed_node_id}"

    def _mark_blocked_nodes(self, graph: TaskGraph) -> bool:
        changed = False
        node_map = {node.id: node for node in graph.nodes}
        for node in graph.nodes:
            if node.status in {"pending", "ready"} and any(
                node_map[dependency].status in {"failed", "blocked", "skipped"} for dependency in node.dependencies
            ):
                node.status = "blocked"
                node.error = "A dependency failed or was blocked."
                changed = True
        return changed

    def _audit(self, action: str, graph: TaskGraph, node: TaskNode, source: str, error: str | None = None) -> None:
        if self.audit_logger is None:
            return
        details = {
            "source": source,
            "graph_id": graph.id,
            "node_id": node.id,
            "task_type": node.task_type,
            "status": node.status,
        }
        if error:
            details["error"] = error
        record = AuditRecord(
            actor_id=node.agent,
            action=action,
            risk_level=_risk_level(node.risk_level),
            decision=AuditDecision.EXECUTED if action.endswith("completed") else AuditDecision.CREATED,
            details=details,
        )
        self.audit_logger.log(record)


def _model_dump(value: Any) -> dict:
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return {}


def _risk_level(value: str) -> RiskLevel:
    normalized = value.strip().upper()
    if normalized in RiskLevel.__members__:
        return RiskLevel[normalized]
    for level in RiskLevel:
        if level.value == normalized:
            return level
    return RiskLevel.LOW


def _summary_for_status(status: str) -> str:
    if status == "completed":
        return "Task graph completed."
    if status == "blocked":
        return "Task graph is blocked."
    if status == "partial":
        return "Task graph partially completed."
    return "Task graph failed."
