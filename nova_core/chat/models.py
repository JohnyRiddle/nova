"""Chat history models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4


ChatRole = Literal["user", "assistant", "system", "tool"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_session_id() -> str:
    return f"session_{uuid4().hex}"


def new_message_id() -> str:
    return f"msg_{uuid4().hex}"


@dataclass
class ChatMessage:
    id: str
    role: ChatRole
    content: str
    created_at: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(cls, role: ChatRole, content: str, metadata: dict[str, Any] | None = None) -> "ChatMessage":
        return cls(id=new_message_id(), role=role, content=content, created_at=utc_now(), metadata=metadata or {})

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatMessage":
        return cls(
            id=str(data["id"]),
            role=data["role"],
            content=str(data["content"]),
            created_at=str(data["created_at"]),
            metadata=dict(data.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class ChatSession:
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ChatMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(cls, title: str = "New Chat", metadata: dict[str, Any] | None = None) -> "ChatSession":
        now = utc_now()
        return cls(
            id=new_session_id(),
            title=title or "New Chat",
            created_at=now,
            updated_at=now,
            metadata=metadata or {},
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatSession":
        return cls(
            id=str(data["id"]),
            title=str(data.get("title") or "New Chat"),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
            messages=[ChatMessage.from_dict(item) for item in data.get("messages") or []],
            metadata=dict(data.get("metadata") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "messages": [message.to_dict() for message in self.messages],
            "metadata": self.metadata,
        }

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "message_count": len(self.messages),
        }
