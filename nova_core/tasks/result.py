"""Structured task graph execution results."""

from __future__ import annotations

from dataclasses import dataclass, field


TASK_RESULT_STATUSES = {"completed", "failed", "partial", "blocked"}


@dataclass
class TaskNodeResult:
    node_id: str
    task_type: str
    agent: str
    success: bool
    output_text: str = ""
    data: dict = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "task_type": self.task_type,
            "agent": self.agent,
            "success": self.success,
            "output_text": self.output_text,
            "data": dict(self.data),
            "error": self.error,
        }


@dataclass
class TaskResult:
    graph_id: str
    status: str = "completed"
    results: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    summary: str = ""
    metadata: dict = field(default_factory=dict)
    node_results: list[TaskNodeResult] = field(default_factory=list)
    goal: str = ""

    def __init__(
        self,
        graph_id: str,
        status: str = "completed",
        results: dict | None = None,
        errors: list[str] | None = None,
        summary: str = "",
        metadata: dict | None = None,
        node_results: list[TaskNodeResult] | None = None,
        goal: str = "",
        *,
        success: bool | None = None,
        output_text: str | None = None,
        data: dict | None = None,
        error: str | None = None,
    ) -> None:
        if success is not None and status == "completed":
            status = "completed" if success else "failed"
        if status not in TASK_RESULT_STATUSES:
            raise ValueError(f"Unsupported task result status: {status}")
        self.graph_id = graph_id
        self.status = status
        self.results = dict(results or data or {})
        self.errors = list(errors or ([error] if error else []))
        self.summary = summary if output_text is None else output_text
        self.metadata = dict(metadata or {})
        self.node_results = list(node_results or [])
        self.goal = goal

    @property
    def success(self) -> bool:
        return self.status == "completed"

    @property
    def output_text(self) -> str:
        return self.summary

    @output_text.setter
    def output_text(self, value: str) -> None:
        self.summary = value

    @property
    def data(self) -> dict:
        return self.results

    @data.setter
    def data(self, value: dict) -> None:
        self.results = value

    @property
    def error(self) -> str | None:
        return self.errors[0] if self.errors else None

    @error.setter
    def error(self, value: str | None) -> None:
        self.errors = [value] if value else []

    def result_for(self, node_id: str) -> TaskNodeResult | None:
        return next((result for result in self.node_results if result.node_id == node_id), None)

    def to_dict(self) -> dict:
        return {
            "graph_id": self.graph_id,
            "status": self.status,
            "results": dict(self.results),
            "errors": list(self.errors),
            "summary": self.summary,
            "metadata": dict(self.metadata),
        }
