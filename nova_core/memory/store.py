"""JSON-file memory store."""

from __future__ import annotations

import json
from pathlib import Path

from nova_core.memory.errors import MemoryStoreError
from nova_core.memory.models import MemoryItem, MemorySensitivity, MemoryType, utc_now


class MemoryStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._ensure_file()

    def add(self, item: MemoryItem) -> MemoryItem:
        items = self._read_all()
        items.append(item)
        self._write_all(items)
        return item

    def get(self, memory_id: str) -> MemoryItem | None:
        return next((item for item in self._read_all() if item.memory_id == memory_id), None)

    def list(
        self,
        type: MemoryType | None = None,
        tag: str | None = None,
        sensitivity: MemorySensitivity | None = None,
    ) -> list[MemoryItem]:
        items = self._read_all()
        if type is not None:
            items = [item for item in items if item.type == type]
        if tag is not None:
            items = [item for item in items if tag in item.tags]
        if sensitivity is not None:
            items = [item for item in items if item.sensitivity == sensitivity]
        return items

    def delete(self, memory_id: str) -> bool:
        items = self._read_all()
        remaining = [item for item in items if item.memory_id != memory_id]
        if len(remaining) == len(items):
            return False
        self._write_all(remaining)
        return True

    def update(
        self,
        memory_id: str,
        content: str | None = None,
        tags: list[str] | None = None,
    ) -> MemoryItem:
        items = self._read_all()
        for index, item in enumerate(items):
            if item.memory_id == memory_id:
                updated = item.model_copy(
                    update={
                        "content": content if content is not None else item.content,
                        "tags": tags if tags is not None else item.tags,
                        "updated_at": utc_now(),
                    }
                )
                items[index] = updated
                self._write_all(items)
                return updated
        raise MemoryStoreError(f"Memory item not found: {memory_id}")

    def _ensure_file(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]\n", encoding="utf-8")

    def _read_all(self) -> list[MemoryItem]:
        self._ensure_file()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise MemoryStoreError("Memory store JSON is corrupted.") from exc
        if not isinstance(raw, list):
            raise MemoryStoreError("Memory store JSON must contain a list.")
        try:
            return [MemoryItem.model_validate(item) for item in raw]
        except Exception as exc:
            raise MemoryStoreError("Memory store contains invalid items.") from exc

    def _write_all(self, items: list[MemoryItem]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = [item.model_dump(mode="json") for item in items]
        self.path.write_text(
            json.dumps(serialized, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
