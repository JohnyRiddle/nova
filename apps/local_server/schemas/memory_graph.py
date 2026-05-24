"""Memory graph API schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MemoryNodeCreateRequest(BaseModel):
    type: str
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    confidence: float = 1.0
    source: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemoryNodeUpdateRequest(BaseModel):
    title: str | None = None
    content: str | None = None
    tags: list[str] | None = None
    confidence: float | None = None
    metadata: dict[str, Any] | None = None


class MemoryNodeResponse(BaseModel):
    id: str
    type: str
    title: str
    content: str
    tags: list[str]
    confidence: float
    created_at: str
    updated_at: str
    archived: bool
    source: dict[str, Any]
    metadata: dict[str, Any]


class MemoryNodeListResponse(BaseModel):
    nodes: list[MemoryNodeResponse]


class MemoryEdgeCreateRequest(BaseModel):
    source_node_id: str
    target_node_id: str
    relation: str
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemoryEdgeResponse(BaseModel):
    id: str
    source_node_id: str
    target_node_id: str
    relation: str
    confidence: float
    created_at: str
    updated_at: str
    archived: bool
    metadata: dict[str, Any]


class MemoryEdgeListResponse(BaseModel):
    edges: list[MemoryEdgeResponse]


class MemoryGraphExportResponse(BaseModel):
    nodes: list[MemoryNodeResponse]
    edges: list[MemoryEdgeResponse]


class MemoryGraphStatsResponse(BaseModel):
    enabled: bool
    storage: str
    nodes_count: int
    edges_count: int
    archived_nodes_count: int
    archived_edges_count: int
    graph_dir: str
