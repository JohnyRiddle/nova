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
