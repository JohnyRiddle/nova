"""Memory models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryType(StrEnum):
    PREFERENCE = "preference"
    PROJECT_FACT = "project_fact"
    NOTE = "note"
    TASK = "task"
    CONVERSATION_SUMMARY = "conversation_summary"
    SYSTEM = "system"


class MemorySensitivity(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    PRIVATE = "private"
    SENSITIVE = "sensitive"
    CRITICAL = "critical"


class MemoryItem(BaseModel):
    memory_id: str = Field(default_factory=lambda: f"memory_{uuid4().hex[:12]}")
    type: MemoryType
    sensitivity: MemorySensitivity
    content: str
    tags: list[str] = Field(default_factory=list)
    source: str = "user"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    created_by: str | None = None
