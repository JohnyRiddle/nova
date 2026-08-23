import pytest

from nova_core.tasks import TaskGraph, TaskGraphError, TaskNode


def test_task_graph_validates_unique_node_ids() -> None:
    graph = TaskGraph(original_request="ok", nodes=[TaskNode(id="a"), TaskNode(id="b", dependencies=["a"])])

    graph.validate()


def test_task_graph_rejects_duplicate_node_ids() -> None:
    graph = TaskGraph(original_request="duplicate", nodes=[TaskNode(id="a"), TaskNode(id="a")])

    with pytest.raises(TaskGraphError, match="duplicate"):
        graph.validate()


def test_task_graph_rejects_missing_dependency() -> None:
    graph = TaskGraph(original_request="missing", nodes=[TaskNode(id="a", dependencies=["missing"])])

    with pytest.raises(TaskGraphError, match="missing"):
        graph.validate()


def test_task_graph_rejects_cycles() -> None:
    graph = TaskGraph(
        original_request="cycle",
        nodes=[TaskNode(id="a", dependencies=["b"]), TaskNode(id="b", dependencies=["a"])],
    )

    with pytest.raises(TaskGraphError, match="cycle"):
        graph.validate()


def test_get_ready_nodes_returns_nodes_with_satisfied_dependencies() -> None:
    graph = TaskGraph(original_request="ready", nodes=[TaskNode(id="a"), TaskNode(id="b", dependencies=["a"])])

    assert [node.id for node in graph.get_ready_nodes()] == ["a"]
    graph.mark_completed("a", {"value": 1})

    assert [node.id for node in graph.get_ready_nodes()] == ["b"]


def test_get_ready_nodes_does_not_return_nodes_with_failed_dependencies() -> None:
    graph = TaskGraph(original_request="failed", nodes=[TaskNode(id="a"), TaskNode(id="b", dependencies=["a"])])

    graph.mark_failed("a", "boom")

    assert graph.get_ready_nodes() == []


def test_completed_graph_returns_is_completed_true() -> None:
    graph = TaskGraph(original_request="done", nodes=[TaskNode(id="a"), TaskNode(id="b", dependencies=["a"])])

    graph.mark_completed("a")
    graph.mark_completed("b")

    assert graph.is_completed() is True


def test_failed_node_returns_has_failed_true() -> None:
    graph = TaskGraph(original_request="fail", nodes=[TaskNode(id="a")])

    graph.mark_failed("a", "boom")

    assert graph.has_failed() is True


def test_mark_completed_stores_output_data() -> None:
    graph = TaskGraph(original_request="output", nodes=[TaskNode(id="a")])

    graph.mark_completed("a", {"answer": 42})

    assert graph.get_node("a").output_data == {"answer": 42}


def test_task_graph_serializes() -> None:
    graph = TaskGraph(original_request="serialize", nodes=[TaskNode(id="a")], metadata={"phase": 36})

    assert graph.to_dict()["metadata"] == {"phase": 36}
