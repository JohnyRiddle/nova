from nova_core.memory import MemoryQuery


def test_memory_query_defaults_work() -> None:
    query = MemoryQuery()

    assert query.query == ""
    assert query.memory_types == []
    assert query.tags == []
    assert query.privacy_level is None
    assert query.limit == 10
    assert query.include_archived is False
