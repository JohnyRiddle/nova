import pytest

from nova_core.config import AppSettings
from nova_core.memory_graph import FileMemoryGraphStorage, MemoryGraphService
from nova_core.memory_graph.errors import MemoryGraphDisabledError, MemoryGraphNotFoundError, MemoryGraphValidationError


def make_service(tmp_path, *, max_nodes: int = 10000, max_edges: int = 50000) -> MemoryGraphService:
    settings = AppSettings(nova_home=tmp_path)
    settings.memory_graph.max_nodes = max_nodes
    settings.memory_graph.max_edges = max_edges
    return MemoryGraphService(
        FileMemoryGraphStorage(tmp_path / "graph", max_nodes=max_nodes, max_edges=max_edges),
        settings,
    )


def test_create_search_filter_update_node(tmp_path) -> None:
    service = make_service(tmp_path)
    node = service.create_node(
        type="project",
        title="NOVA",
        content="Local AI operating system",
        tags=["nova", "ai-os"],
        source={"type": "manual"},
    )

    assert service.get_node(node.id).title == "NOVA"
    assert service.list_nodes(q="operating")[0].id == node.id
    assert service.list_nodes(type="project")[0].id == node.id
    assert service.list_nodes(tag="nova")[0].id == node.id
    assert service.update_node(node.id, {"title": "NOVA Project"}).title == "NOVA Project"


def test_archive_delete_node_and_edges(tmp_path) -> None:
    service = make_service(tmp_path)
    source = service.create_node(type="project", title="NOVA", content="AI OS")
    target = service.create_node(type="device", title="Server", content="Xeon")
    edge = service.create_edge(source_node_id=source.id, target_node_id=target.id, relation="uses")

    assert service.delete_node(source.id) is True
    assert service.get_node(source.id).archived is True
    assert service.list_node_edges(target.id, include_archived=True)[0].id == edge.id
    assert service.list_node_edges(target.id, include_archived=True)[0].archived is True


def test_create_edge_validation(tmp_path) -> None:
    service = make_service(tmp_path)
    node = service.create_node(type="project", title="NOVA", content="AI OS")

    with pytest.raises(MemoryGraphNotFoundError):
        service.create_edge(source_node_id=node.id, target_node_id="mem_node_" + "a" * 32, relation="uses")
    with pytest.raises(MemoryGraphValidationError):
        service.create_edge(source_node_id=node.id, target_node_id=node.id, relation="uses")


def test_export_and_stats(tmp_path) -> None:
    service = make_service(tmp_path)
    service.create_node(type="project", title="NOVA", content="AI OS")

    assert len(service.export_graph()["nodes"]) == 1
    stats = service.stats()
    assert stats["nodes_count"] == 1
    assert stats["edges_count"] == 0


def test_disabled_and_manual_write_disabled(tmp_path) -> None:
    service = make_service(tmp_path)
    service.settings.memory_graph.enabled = False
    with pytest.raises(MemoryGraphDisabledError):
        service.create_node(type="project", title="NOVA", content="AI OS")

    service.settings.memory_graph.enabled = True
    service.settings.memory_graph.allow_manual_write = False
    with pytest.raises(MemoryGraphDisabledError):
        service.create_node(type="project", title="NOVA", content="AI OS")
