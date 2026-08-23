"""Core Memory v2 type constants."""

from __future__ import annotations

from enum import StrEnum


class MemoryType(StrEnum):
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    SEMANTIC = "semantic"
    SESSION = "session"
    PROJECT = "project"
    USER_PREFERENCES = "user_preferences"
    SYSTEM = "system"
    PREFERENCE = "preference"
    PROJECT_FACT = "project_fact"
    NOTE = "note"
    TASK = "task"
    CONVERSATION_SUMMARY = "conversation_summary"


class MemoryPrivacyLevel(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    PRIVATE = "private"
    SENSITIVE = "sensitive"
    CRITICAL = "critical"


class MemoryRetentionPolicy(StrEnum):
    EPHEMERAL = "ephemeral"
    SESSION = "session"
    PERSISTENT = "persistent"
    ARCHIVED = "archived"


MemorySensitivity = MemoryPrivacyLevel
