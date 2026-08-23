"""Local JSON Core Memory store."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from nova_core.memory.errors import MemoryStoreError
from nova_core.memory.item import MemoryItem, utc_now_iso
from nova_core.memory.query import MemoryQuery
from nova_core.memory.types import MemoryPrivacyLevel, MemoryRetentionPolicy, MemoryType


class MemoryStore:
    """Deterministic JSON-backed memory store."""

    def __init__(self, path: str | Path) -> None:
        self.path = _normalize_path(Path(path))
        self._ensure_file()

    def add(self, item: MemoryItem) -> MemoryItem:
        items = self._read_all(strict=True)
        items = [existing for existing in items if existing.id != item.id]
        items.append(item)
        self._write_all(items)
        return item

    def get(self, memory_id: str) -> MemoryItem | None:
        return next((item for item in self._read_all(strict=True) if item.id == memory_id), None)

    def update(self, memory_id: str, **fields: Any) -> MemoryItem:
        items = self._read_all(strict=True)
        for index, item in enumerate(items):
            if item.id != memory_id:
                continue
            data = item.model_dump()
            data.update({key: value for key, value in fields.items() if value is not None})
            data["updated_at"] = utc_now_iso()
            updated = MemoryItem.model_validate(data)
            items[index] = updated
            self._write_all(items)
            return updated
        raise MemoryStoreError(f"Memory item not found: {memory_id}")

    def delete(self, memory_id: str) -> bool:
        items = self._read_all(strict=True)
        remaining = [item for item in items if item.id != memory_id]
        if len(remaining) == len(items):
            return False
        self._write_all(remaining)
        return True

    def archive(self, memory_id: str) -> MemoryItem | None:
        item = self.get(memory_id)
        if item is None:
            return None
        return self.update(memory_id, retention_policy=MemoryRetentionPolicy.ARCHIVED.value)

    def search(self, query: MemoryQuery) -> list[MemoryItem]:
        items = self._read_all(strict=False)
        if not query.include_archived:
            items = [item for item in items if item.retention_policy != MemoryRetentionPolicy.ARCHIVED.value]
        if query.memory_types:
            types = {_value(memory_type) for memory_type in query.memory_types}
            items = [item for item in items if item.memory_type in types]
        if query.tags:
            tags = set(query.tags)
            items = [item for item in items if tags.issubset(set(item.tags))]
        if query.privacy_level:
            items = [item for item in items if item.privacy_level == query.privacy_level]
        if query.query:
            lowered = query.query.lower()
            items = [
                item
                for item in items
                if lowered in item.content.lower()
                or any(lowered in tag.lower() for tag in item.tags)
                or lowered in json.dumps(item.metadata, ensure_ascii=False).lower()
            ]
        return items[: max(query.limit, 0)]

    def list_all(self, include_archived: bool = False) -> list[MemoryItem]:
        items = self._read_all(strict=False)
        if include_archived:
            return items
        return [item for item in items if item.retention_policy != MemoryRetentionPolicy.ARCHIVED.value]

    def list(
        self,
        type: MemoryType | str | None = None,
        tag: str | None = None,
        sensitivity: MemoryPrivacyLevel | str | None = None,
    ) -> list[MemoryItem]:
        items = self._read_all(strict=True)
        if type is not None:
            expected_type = _value(type)
            items = [item for item in items if item.memory_type == expected_type]
        if tag is not None:
            items = [item for item in items if tag in item.tags]
        if sensitivity is not None:
            expected_privacy = _value(sensitivity)
            items = [item for item in items if item.privacy_level == expected_privacy]
        return items

    def _ensure_file(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]\n", encoding="utf-8")

    def _read_all(self, *, strict: bool) -> list[MemoryItem]:
        self._ensure_file()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise MemoryStoreError("Memory store JSON must contain a list.")
            return [MemoryItem.model_validate(item) for item in raw]
        except MemoryStoreError:
            if strict:
                raise
            return []
        except Exception as exc:
            if strict:
                raise MemoryStoreError("Memory store JSON is corrupted.") from exc
            return []

    def _write_all(self, items: list[MemoryItem]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = [item.model_dump(mode="json") for item in items]
        self.path.write_text(json.dumps(serialized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _normalize_path(path: Path) -> Path:
    if path.suffix:
        return path
    return path / "memory.json"


def _value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)
