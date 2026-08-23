import json

import pytest

from nova_core.memory import MemoryItem, MemoryQuery, MemorySensitivity, MemoryStore, MemoryStoreError, MemoryType


def test_empty_store_is_created(tmp_path) -> None:
    path = tmp_path / "memory" / "memory.json"

    store = MemoryStore(path)

    assert path.exists()
    assert store.list() == []


def test_add_get_list_delete_and_utf8(tmp_path) -> None:
    store = MemoryStore(tmp_path / "memory.json")
    item = MemoryItem(
        type=MemoryType.NOTE,
        sensitivity=MemorySensitivity.PRIVATE,
        content="Я работаю над проектом NOVA",
        tags=["nova"],
    )

    stored = store.add(item)

    assert store.get(stored.memory_id).content == "Я работаю над проектом NOVA"
    assert store.list(tag="nova") == [stored]
    assert store.list(type=MemoryType.NOTE) == [stored]
    assert store.delete(stored.memory_id) is True
    assert store.get(stored.memory_id) is None


def test_update_memory_item(tmp_path) -> None:
    store = MemoryStore(tmp_path / "memory.json")
    item = store.add(
        MemoryItem(
            type=MemoryType.NOTE,
            sensitivity=MemorySensitivity.PRIVATE,
            content="old",
        )
    )

    updated = store.update(item.memory_id, content="new", tags=["updated"])

    assert updated.content == "new"
    assert updated.tags == ["updated"]
    assert store.get(item.memory_id).content == "new"


def test_memory_store_can_archive_items(tmp_path) -> None:
    store = MemoryStore(tmp_path / "memory.json")
    item = store.add(MemoryItem(content="archive me"))

    archived = store.archive(item.id)

    assert archived.retention_policy == "archived"
    assert store.list_all() == []
    assert store.list_all(include_archived=True)[0].id == item.id


def test_memory_store_can_search_items(tmp_path) -> None:
    store = MemoryStore(tmp_path / "memory.json")
    store.add(MemoryItem(content="project NOVA memory", memory_type="project", tags=["nova"]))
    store.add(MemoryItem(content="other", memory_type="long_term", tags=["misc"]))

    results = store.search(MemoryQuery(query="NOVA", memory_types=["project"], tags=["nova"]))

    assert [item.content for item in results] == ["project NOVA memory"]


def test_memory_store_handles_missing_storage_directory(tmp_path) -> None:
    path = tmp_path / "missing" / "memory.json"

    store = MemoryStore(path)

    assert path.exists()
    assert store.list_all() == []


def test_memory_store_handles_corrupt_json_safely_for_v2_reads(tmp_path) -> None:
    path = tmp_path / "memory.json"
    path.write_text("{not-json", encoding="utf-8")
    store = MemoryStore(path)

    assert store.list_all() == []
    assert store.search(MemoryQuery(query="anything")) == []


def test_corrupted_json_raises_memory_store_error(tmp_path) -> None:
    path = tmp_path / "memory.json"
    path.write_text("{not-json", encoding="utf-8")

    store = MemoryStore(path)

    with pytest.raises(MemoryStoreError):
        store.list()


def test_json_is_human_readable(tmp_path) -> None:
    path = tmp_path / "memory.json"
    store = MemoryStore(path)
    store.add(
        MemoryItem(
            type=MemoryType.NOTE,
            sensitivity=MemorySensitivity.PUBLIC,
            content="hello",
        )
    )

    raw = path.read_text(encoding="utf-8")

    assert "\n  {" in raw
    assert json.loads(raw)[0]["content"] == "hello"
