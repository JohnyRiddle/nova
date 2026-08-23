"""Deterministic task graph primitives for NOVA Core."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid5, NAMESPACE_URL


TASK_NODE_STATUSES = {"pending", "ready", "running", "completed", "failed", "skipped", "blocked"}


class TaskGraphError(ValueError):
    """Raised when a task graph is invalid or cannot be ordered."""


@dataclass
class TaskNode:
    """One inspectable step in a deterministic task graph."""

    id: str
    name: str = ""
    description: str = ""
    task_type: str = "general"
    required_capability: str | None = None
    agent_name: str | None = None
    dependencies: list[str] = field(default_factory=list)
    status: str = "pending"
    risk_level: str = "low"
    privacy_level: str = "normal"
    input_data: dict = field(default_factory=dict)
    output_data: dict = field(default_factory=dict)
    error: str | None = None
    capabilities: list[str] = field(default_factory=list)
    input_keys: list[str] = field(default_factory=list)
    output_key: str | None = None

    def __init__(
        self,
        id: str,
        name: str = "",
        description: str = "",
        task_type: str = "general",
        required_capability: str | None = None,
        agent_name: str | None = None,
        dependencies: list[str] | None = None,
        status: str = "pending",
        risk_level: str = "low",
        privacy_level: str = "normal",
        input_data: dict | None = None,
        output_data: dict | None = None,
        error: str | None = None,
        *,
        agent: str | None = None,
        depends_on: list[str] | None = None,
        capabilities: list[str] | None = None,
        input_keys: list[str] | None = None,
        output_key: str | None = None,
    ) -> None:
        if not id.strip():
            raise ValueError("TaskNode id must not be blank.")
        if status not in TASK_NODE_STATUSES:
            raise ValueError(f"Unsupported task node status: {status}")
        self.id = id.strip()
        self.name = (name or id).strip()
        self.description = description.strip()
        self.task_type = task_type.strip() or "general"
        self.required_capability = required_capability
        self.agent_name = agent_name or agent
        self.dependencies = list(dependencies if dependencies is not None else depends_on or [])
        self.status = status
        self.risk_level = risk_level
        self.privacy_level = privacy_level
        self.input_data = dict(input_data or {})
        self.output_data = dict(output_data or {})
        self.error = error
        self.capabilities = list(capabilities or ([required_capability] if required_capability else []))
        self.input_keys = list(input_keys or [])
        self.output_key = output_key

    @property
    def agent(self) -> str:
        return self.agent_name or "general_agent"

    @agent.setter
    def agent(self, value: str | None) -> None:
        self.agent_name = value

    @property
    def depends_on(self) -> list[str]:
        return self.dependencies

    @depends_on.setter
    def depends_on(self, value: list[str]) -> None:
        self.dependencies = value

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "task_type": self.task_type,
            "required_capability": self.required_capability,
            "agent_name": self.agent_name,
            "dependencies": list(self.dependencies),
            "status": self.status,
            "risk_level": self.risk_level,
            "privacy_level": self.privacy_level,
            "input_data": dict(self.input_data),
            "output_data": dict(self.output_data),
            "error": self.error,
        }


@dataclass
class TaskGraph:
    """A deterministic directed acyclic graph of task nodes."""

    id: str
    original_request: str
    nodes: list[TaskNode] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def __init__(
        self,
        id: str | None = None,
        original_request: str | None = None,
        nodes: list[TaskNode] | None = None,
        metadata: dict | None = None,
        *,
        graph_id: str | None = None,
        goal: str | None = None,
    ) -> None:
        request = original_request if original_request is not None else goal or ""
        self.id = id or graph_id or _stable_graph_id(request)
        self.original_request = request
        self.nodes = list(nodes or [])
        self.metadata = dict(metadata or {})

    @property
    def graph_id(self) -> str:
        return self.id

    @graph_id.setter
    def graph_id(self, value: str) -> None:
        self.id = value

    @property
    def goal(self) -> str:
        return self.original_request

    @goal.setter
    def goal(self, value: str) -> None:
        self.original_request = value

    def add_node(self, node: TaskNode) -> None:
        self.nodes.append(node)
        self.validate()

    def get_node(self, node_id: str) -> TaskNode | None:
        return self._node_map().get(node_id)

    def get_ready_nodes(self) -> list[TaskNode]:
        node_map = self._node_map()
        ready: list[TaskNode] = []
        for node in self.execution_order():
            if node.status not in {"pending", "ready"}:
                continue
            dependency_statuses = [node_map[dependency].status for dependency in node.dependencies]
            if dependency_statuses and any(status != "completed" for status in dependency_statuses):
                continue
            ready.append(node)
        return ready

    def mark_running(self, node_id: str) -> None:
        self._require_node(node_id).status = "running"

    def mark_completed(self, node_id: str, output_data: dict | None = None) -> None:
        node = self._require_node(node_id)
        node.status = "completed"
        node.output_data = dict(output_data or {})
        node.error = None

    def mark_failed(self, node_id: str, error: str) -> None:
        node = self._require_node(node_id)
        node.status = "failed"
        node.error = error

    def is_completed(self) -> bool:
        return bool(self.nodes) and all(node.status == "completed" for node in self.nodes)

    def has_failed(self) -> bool:
        return any(node.status == "failed" for node in self.nodes)

    def validate(self) -> None:
        self.execution_order()

    def validate_graph(self) -> None:
        self.validate()

    def execution_order(self) -> list[TaskNode]:
        node_map: dict[str, TaskNode] = {}
        for node in self.nodes:
            if node.id in node_map:
                raise TaskGraphError(f"Task graph contains duplicate node id: {node.id}")
            node_map[node.id] = node

        for node in self.nodes:
            missing = [dependency for dependency in node.dependencies if dependency not in node_map]
            if missing:
                raise TaskGraphError(f"Task node '{node.id}' depends on missing nodes: {', '.join(missing)}")

        incoming = {node.id: set(node.dependencies) for node in self.nodes}
        outgoing: dict[str, list[str]] = {node.id: [] for node in self.nodes}
        index = {node.id: position for position, node in enumerate(self.nodes)}
        for node in self.nodes:
            for dependency in node.dependencies:
                outgoing[dependency].append(node.id)

        ready = sorted((node.id for node in self.nodes if not incoming[node.id]), key=index.__getitem__)
        ordered: list[TaskNode] = []
        while ready:
            current_id = ready.pop(0)
            ordered.append(node_map[current_id])
            for child_id in sorted(outgoing[current_id], key=index.__getitem__):
                incoming[child_id].discard(current_id)
                if not incoming[child_id] and child_id not in ready:
                    ready.append(child_id)
            ready.sort(key=index.__getitem__)

        if len(ordered) != len(self.nodes):
            raise TaskGraphError("Task graph contains a dependency cycle.")
        return ordered

    def root_nodes(self) -> list[TaskNode]:
        return [node for node in self.nodes if not node.dependencies]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "original_request": self.original_request,
            "nodes": [node.to_dict() for node in self.nodes],
            "metadata": dict(self.metadata),
        }

    def _node_map(self) -> dict[str, TaskNode]:
        return {node.id: node for node in self.nodes}

    def _require_node(self, node_id: str) -> TaskNode:
        node = self.get_node(node_id)
        if node is None:
            raise TaskGraphError(f"Task node not found: {node_id}")
        return node


def _stable_graph_id(request: str) -> str:
    stable = uuid5(NAMESPACE_URL, f"nova-task-graph:{request.strip().lower()}")
    return f"task_graph_{stable.hex[:12]}"
