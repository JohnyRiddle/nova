"""Memory graph models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from nova_core.memory_graph.errors import MemoryGraphValidationError

ALLOWED_NODE_TYPES = {
    "person",
    "project",
    "device",
    "preference",
    "fact",
    "task",
    "system",
    "concept",
    "location",
    "organization",
}

ALLOWED_RELATIONS = {
    "relates_to",
    "belongs_to",
    "uses",
    "prefers",
    "requires",
    "works_on",
    "configured_as",
    "mentioned_in",
    "depends_on",
    "located_at",
    "created_for",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_node_id() -> str:
    return f"mem_node_{uuid4().hex}"


def new_edge_id() -> str:
    return f"mem_edge_{uuid4().hex}"


def validate_node_type(node_type: str) -> str:
    normalized = str(node_type).strip().lower()
    if normalized not in ALLOWED_NODE_TYPES:
        raise MemoryGraphValidationError("Unknown memory node type")
    return normalized


def validate_relation(relation: str) -> str:
    normalized = str(relation).strip().lower()
    if normalized not in ALLOWED_RELATIONS:
        raise MemoryGraphValidationError("Unknown memory edge relation")
    return normalized


@dataclass
class MemoryNode:
    id: str
    type: str
    title: str
    content: str
    tags: list[str] = field(default_factory=list)
    confidence: float = 1.0
    created_at: str = ""
    updated_at: str = ""
    archived: bool = False
    source: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        type: str,
        title: str,
        content: str,
        tags: list[str] | None = None,
        confidence: float = 1.0,
        source: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "MemoryNode":
        now = utc_now()
        return cls(
            id=new_node_id(),
            type=validate_node_type(type),
            title=title,
            content=content,
            tags=tags or [],
            confidence=confidence,
            created_at=now,
            updated_at=now,
            source=source or {},
            metadata=metadata or {},
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MemoryNode":
        return cls(
            id=str(data["id"]),
            type=validate_node_type(str(data["type"])),
            title=str(data.get("title") or ""),
            content=str(data.get("content") or ""),
            tags=[str(tag) for tag in data.get("tags") or []],
            confidence=float(data.get("confidence", 1.0)),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            archived=bool(data.get("archived", False)),
            source=dict(data.get("source") or {}),
            metadata=dict(data.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "content": self.content,
            "tags": self.tags,
            "confidence": self.confidence,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "archived": self.archived,
            "source": self.source,
            "metadata": self.metadata,
        }


@dataclass
class MemoryEdge:
    id: str
    source_node_id: str
    target_node_id: str
    relation: str
    confidence: float = 1.0
    created_at: str = ""
    updated_at: str = ""
    archived: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        source_node_id: str,
        target_node_id: str,
        relation: str,
        confidence: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> "MemoryEdge":
        now = utc_now()
        return cls(
            id=new_edge_id(),
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            relation=validate_relation(relation),
            confidence=confidence,
            created_at=now,
            updated_at=now,
            metadata=metadata or {},
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MemoryEdge":
        return cls(
            id=str(data["id"]),
            source_node_id=str(data["source_node_id"]),
            target_node_id=str(data["target_node_id"]),
            relation=validate_relation(str(data["relation"])),
            confidence=float(data.get("confidence", 1.0)),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            archived=bool(data.get("archived", False)),
            metadata=dict(data.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source_node_id": self.source_node_id,
            "target_node_id": self.target_node_id,
            "relation": self.relation,
            "confidence": self.confidence,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "archived": self.archived,
            "metadata": self.metadata,
        }
