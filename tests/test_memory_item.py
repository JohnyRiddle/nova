from nova_core.memory import MemoryItem


def test_memory_item_defaults_work() -> None:
    item = MemoryItem(content="hello")

    assert item.id.startswith("memory_")
    assert item.memory_type == "long_term"
    assert item.tags == []
    assert item.metadata == {}
    assert item.privacy_level == "private"
    assert item.retention_policy == "persistent"


def test_memory_item_legacy_aliases_work() -> None:
    item = MemoryItem(memory_id="memory_a", type="note", sensitivity="internal", created_by="user")

    assert item.id == "memory_a"
    assert item.memory_id == "memory_a"
    assert item.memory_type == "note"
    assert item.privacy_level == "internal"
    assert item.owner == "user"
