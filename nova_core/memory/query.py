"""Core Memory v2 query model."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MemoryQuery:
    query: str = ""
    memory_types: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    privacy_level: str | None = None
    limit: int = 10
    include_archived: bool = False

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "memory_types": list(self.memory_types),
            "tags": list(self.tags),
            "privacy_level": self.privacy_level,
            "limit": self.limit,
            "include_archived": self.include_archived,
        }
