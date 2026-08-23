"""Backward-compatible memory model exports."""

from __future__ import annotations

from datetime import datetime, timezone

from nova_core.memory.item import MemoryItem
from nova_core.memory.types import MemoryPrivacyLevel, MemoryRetentionPolicy, MemorySensitivity, MemoryType


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


__all__ = [
    "MemoryItem",
    "MemoryPrivacyLevel",
    "MemoryRetentionPolicy",
    "MemorySensitivity",
    "MemoryType",
    "utc_now",
]
