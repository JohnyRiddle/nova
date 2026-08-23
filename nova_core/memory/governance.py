"""Memory governance rules."""

from __future__ import annotations

from nova_core.memory.errors import MemoryGovernanceError
from nova_core.memory.models import MemoryItem, MemorySensitivity, MemoryType


class MemoryGovernance:
    def __init__(
        self,
        *,
        max_item_length: int = 2000,
        require_confirmation_for_write: bool = True,
        require_confirmation_for_sensitive: bool = True,
    ) -> None:
        self.max_item_length = max_item_length
        self.require_confirmation_for_write = require_confirmation_for_write
        self.require_confirmation_for_sensitive = require_confirmation_for_sensitive

    def validate_for_write(self, item: MemoryItem, *, allow_system_write: bool = False) -> None:
        if not item.content.strip():
            raise MemoryGovernanceError("Memory content cannot be empty.")
        if len(item.content) > self.max_item_length:
            raise MemoryGovernanceError("Memory content exceeds max_item_length.")
        if item.type == MemoryType.SYSTEM and not allow_system_write:
            raise MemoryGovernanceError("System memory writes require elevated permission.")

    def requires_confirmation(self, item: MemoryItem) -> bool:
        if item.sensitivity in {MemorySensitivity.SENSITIVE, MemorySensitivity.CRITICAL}:
            return self.require_confirmation_for_sensitive
        return self.require_confirmation_for_write

    def can_share_with_cloud(self, item: MemoryItem) -> bool:
        return item.sensitivity not in {
            MemorySensitivity.PRIVATE,
            MemorySensitivity.SENSITIVE,
            MemorySensitivity.CRITICAL,
        }

    def safe_details(self, item: MemoryItem) -> dict:
        return {
            "memory_id": item.memory_id,
            "type": item.type,
            "sensitivity": item.sensitivity,
            "content_length": len(item.content),
            "tag_count": len(item.tags),
            "source": item.source,
        }
