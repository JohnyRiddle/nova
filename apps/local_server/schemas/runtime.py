"""Runtime node schemas."""

from __future__ import annotations

from pydantic import BaseModel


class LLMStatus(BaseModel):
    provider: str
    model: str
    available: bool
    cpu_mode: bool | None = None
    base_url: str | None = None
    error: str | None = None


class RuntimeStatusResponse(BaseModel):
    runtime_id: str
    node_type: str
    mode: str
    nova_home: str
    portable_state_enabled: bool
    remote_enabled: bool
    server_connected: bool
    capabilities: list[str]
    state_categories: list[str] = []
    llm: LLMStatus
    orchestration_enabled: bool = False
    available_agents: list[str] = []
    routing_strategy: str = "local_first"
    cloud_fallback_enabled: bool = False
    task_graph_enabled: bool = False
    deterministic_planning: bool = True
    parallel_execution: bool = False
    stop_on_failure: bool = True
    task_graph_max_nodes: int = 0
    memory_enabled: bool = True
    memory_backend: str = "json"
    memory_local_only_by_default: bool = True
    memory_cloud_context_allowed: bool = False
    state_enabled: bool = False
    latest_snapshot: str | None = None
    backup_count: int = 0
    recovery_available: bool = False
    integrity_status: dict = {}
