"""State, backup, and recovery models."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


SNAPSHOT_TYPES = {"manual", "automatic", "pre_recovery", "shutdown", "startup"}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RuntimeStateSnapshot:
    id: str = field(default_factory=lambda: f"snapshot_{uuid4().hex[:12]}")
    created_at: str = field(default_factory=utc_now_iso)
    runtime_version: str = "unknown"
    memory_summary: dict = field(default_factory=dict)
    active_tasks: list[dict] = field(default_factory=list)
    config_summary: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    integrity_hash: str = ""
    snapshot_type: str = "manual"

    def __post_init__(self) -> None:
        if self.snapshot_type not in SNAPSHOT_TYPES:
            raise ValueError(f"Unsupported snapshot type: {self.snapshot_type}")

    def to_dict(self, *, include_integrity_hash: bool = True) -> dict:
        payload = {
            "id": self.id,
            "created_at": self.created_at,
            "runtime_version": self.runtime_version,
            "memory_summary": dict(self.memory_summary),
            "active_tasks": [dict(task) for task in self.active_tasks],
            "config_summary": dict(self.config_summary),
            "metadata": dict(self.metadata),
            "integrity_hash": self.integrity_hash if include_integrity_hash else "",
            "snapshot_type": self.snapshot_type,
        }
        if not include_integrity_hash:
            payload.pop("integrity_hash")
        return payload

    def stable_json(self, *, include_integrity_hash: bool = True) -> str:
        return json.dumps(self.to_dict(include_integrity_hash=include_integrity_hash), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_dict(cls, data: dict) -> "RuntimeStateSnapshot":
        return cls(
            id=data.get("id", ""),
            created_at=data.get("created_at", ""),
            runtime_version=data.get("runtime_version", "unknown"),
            memory_summary=dict(data.get("memory_summary") or {}),
            active_tasks=list(data.get("active_tasks") or []),
            config_summary=dict(data.get("config_summary") or {}),
            metadata=dict(data.get("metadata") or {}),
            integrity_hash=data.get("integrity_hash", ""),
            snapshot_type=data.get("snapshot_type", "manual"),
        )
