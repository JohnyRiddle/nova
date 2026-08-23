"""Permission-aware Core Memory policy."""

from __future__ import annotations

from nova_core.memory.item import MemoryItem


class MemoryPolicy:
    """Local-first policy for reading, writing, deleting, and cloud use."""

    def __init__(
        self,
        *,
        local_only_by_default: bool = True,
        allow_cloud_memory_context: bool = False,
    ) -> None:
        self.local_only_by_default = local_only_by_default
        self.allow_cloud_memory_context = allow_cloud_memory_context

    def can_read(self, memory_item: MemoryItem, identity=None, context: dict | None = None) -> bool:
        return self._owner_allowed(memory_item, identity)

    def can_write(self, memory_item: MemoryItem, identity=None, context: dict | None = None) -> bool:
        return bool(memory_item.content.strip()) and self._owner_allowed(memory_item, identity)

    def can_send_to_cloud(self, memory_item: MemoryItem, identity=None, context: dict | None = None) -> bool:
        privacy = memory_item.privacy_level.lower()
        if privacy in {"sensitive", "critical"}:
            return False
        if privacy == "private":
            return bool(context and context.get("explicit_cloud_memory_permission")) and self.allow_cloud_memory_context
        if self.local_only_by_default and not self.allow_cloud_memory_context:
            return False
        return True

    def can_delete(self, memory_item: MemoryItem, identity=None, context: dict | None = None) -> bool:
        if memory_item.retention_policy == "archived" and not (context or {}).get("allow_archived_delete", True):
            return False
        return self._owner_allowed(memory_item, identity)

    def _owner_allowed(self, memory_item: MemoryItem, identity=None) -> bool:
        if memory_item.owner is None or identity is None:
            return True
        identity_id = getattr(identity, "user_id", identity)
        return str(memory_item.owner) == str(identity_id)
