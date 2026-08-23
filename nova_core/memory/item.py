"""Core Memory v2 item model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from nova_core.memory.types import MemoryPrivacyLevel, MemoryRetentionPolicy, MemoryType


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class MemoryItem:
    id: str = field(default_factory=lambda: f"memory_{uuid4().hex[:12]}")
    memory_type: str = MemoryType.LONG_TERM.value
    content: str = ""
    metadata: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    source: str = "user"
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    importance: int = 1
    privacy_level: str = MemoryPrivacyLevel.PRIVATE.value
    retention_policy: str = MemoryRetentionPolicy.PERSISTENT.value
    owner: str | None = None

    def __init__(
        self,
        id: str | None = None,
        memory_type: str | MemoryType | None = None,
        content: str = "",
        metadata: dict | None = None,
        tags: list[str] | None = None,
        source: str = "user",
        created_at: str | datetime | None = None,
        updated_at: str | datetime | None = None,
        importance: int = 1,
        privacy_level: str | MemoryPrivacyLevel | None = None,
        retention_policy: str | MemoryRetentionPolicy | None = None,
        owner: str | None = None,
        *,
        memory_id: str | None = None,
        type: str | MemoryType | None = None,
        sensitivity: str | MemoryPrivacyLevel | None = None,
        created_by: str | None = None,
    ) -> None:
        now = utc_now_iso()
        self.id = id or memory_id or f"memory_{uuid4().hex[:12]}"
        self.memory_type = _value(memory_type or type or MemoryType.LONG_TERM)
        self.content = content
        self.metadata = dict(metadata or {})
        self.tags = list(tags or [])
        self.source = source
        self.created_at = _iso(created_at) if created_at is not None else now
        self.updated_at = _iso(updated_at) if updated_at is not None else self.created_at
        self.importance = int(importance)
        self.privacy_level = _value(privacy_level or sensitivity or MemoryPrivacyLevel.PRIVATE)
        self.retention_policy = _value(retention_policy or MemoryRetentionPolicy.PERSISTENT)
        self.owner = owner or created_by

    @property
    def memory_id(self) -> str:
        return self.id

    @memory_id.setter
    def memory_id(self, value: str) -> None:
        self.id = value

    @property
    def type(self) -> MemoryType | str:
        return _memory_type(self.memory_type)

    @type.setter
    def type(self, value: str | MemoryType) -> None:
        self.memory_type = _value(value)

    @property
    def sensitivity(self) -> MemoryPrivacyLevel | str:
        return _privacy_level(self.privacy_level)

    @sensitivity.setter
    def sensitivity(self, value: str | MemoryPrivacyLevel) -> None:
        self.privacy_level = _value(value)

    @property
    def created_by(self) -> str | None:
        return self.owner

    @created_by.setter
    def created_by(self, value: str | None) -> None:
        self.owner = value

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "memory_type": self.memory_type,
            "content": self.content,
            "metadata": dict(self.metadata),
            "tags": list(self.tags),
            "source": self.source,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "importance": self.importance,
            "privacy_level": self.privacy_level,
            "retention_policy": self.retention_policy,
            "owner": self.owner,
        }

    def model_dump(self, mode: str | None = None) -> dict:
        payload = self.to_dict()
        payload.update(
            {
                "memory_id": self.id,
                "type": self.memory_type,
                "sensitivity": self.privacy_level,
                "created_by": self.owner,
            }
        )
        return payload

    @classmethod
    def model_validate(cls, data: dict | "MemoryItem") -> "MemoryItem":
        if isinstance(data, MemoryItem):
            return data
        return cls(**data)

    def model_copy(self, update: dict | None = None) -> "MemoryItem":
        data = self.model_dump()
        data.update(update or {})
        return MemoryItem.model_validate(data)


def _value(value: str | StrEnumLike) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _iso(value: str | datetime) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _memory_type(value: str) -> MemoryType | str:
    try:
        return MemoryType(value)
    except ValueError:
        return value


def _privacy_level(value: str) -> MemoryPrivacyLevel | str:
    try:
        return MemoryPrivacyLevel(value)
    except ValueError:
        return value


class StrEnumLike:
    value: str
