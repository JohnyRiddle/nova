import pytest

from nova_core.memory_graph import FileMemoryGraphStorage, MemoryEdge, MemoryNode
from nova_core.memory_graph.errors import MemoryGraphStorageError, MemoryGraphValidationError


def test_create_get_list_update_archive_delete_node(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph")
    node = storage.create_node(MemoryNode.create(type="project", title="NOVA", content="AI OS"))

    assert storage.get_node(node.id).title == "NOVA"
    assert storage.load_nodes()[0].id == node.id
    updated = storage.update_node(node.id, {"title": "NOVA AI"})
    assert updated.title == "NOVA AI"
    archived = storage.archive_node(node.id)
    assert archived.archived is True
    assert storage.delete_node(node.id) is True
    assert storage.load_nodes() == []


def test_create_edge_and_archive_delete(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph")
    source = storage.create_node(MemoryNode.create(type="project", title="NOVA", content="AI OS"))
    target = storage.create_node(MemoryNode.create(type="device", title="Server", content="Xeon"))
    edge = storage.create_edge(
        MemoryEdge.create(source_node_id=source.id, target_node_id=target.id, relation="uses")
    )

    assert storage.load_edges()[0].id == edge.id
    assert storage.archive_edge(edge.id).archived is True
    assert storage.delete_edge(edge.id) is True


def test_reject_unknown_node_type() -> None:
    with pytest.raises(MemoryGraphValidationError):
        MemoryNode.create(type="unknown", title="Bad", content="Bad")


def test_reject_unknown_relation() -> None:
    with pytest.raises(MemoryGraphValidationError):
        MemoryEdge.create(source_node_id="mem_node_" + "a" * 32, target_node_id="mem_node_" + "b" * 32, relation="bad")


def test_reject_unsafe_ids(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph")

    with pytest.raises(MemoryGraphValidationError):
        storage.get_node("../bad")


def test_max_nodes_and_edges_limits(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph", max_nodes=1, max_edges=0)
    source = storage.create_node(MemoryNode.create(type="project", title="One", content="One"))

    with pytest.raises(MemoryGraphValidationError):
        storage.create_node(MemoryNode.create(type="project", title="Two", content="Two"))
    with pytest.raises(MemoryGraphValidationError):
        storage.create_edge(MemoryEdge.create(source_node_id=source.id, target_node_id=source.id, relation="relates_to"))


def test_corrupted_nodes_json_raises_safe_error(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph")
    storage.initialize()
    storage.nodes_path.write_text("{bad-json", encoding="utf-8")

    with pytest.raises(MemoryGraphStorageError):
        storage.load_nodes()


def test_corrupted_edges_json_raises_safe_error(tmp_path) -> None:
    storage = FileMemoryGraphStorage(tmp_path / "graph")
    storage.initialize()
    storage.edges_path.write_text("{bad-json", encoding="utf-8")

    with pytest.raises(MemoryGraphStorageError):
        storage.load_edges()
