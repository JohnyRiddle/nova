from nova_core.tasks import TaskResult


def test_task_result_defaults_work_correctly() -> None:
    result = TaskResult(graph_id="graph")

    assert result.status == "completed"
    assert result.results == {}
    assert result.errors == []
    assert result.metadata == {}


def test_task_result_to_dict_uses_core_fields() -> None:
    result = TaskResult(graph_id="graph", status="blocked", errors=["blocked"], metadata={"phase": 36})

    payload = result.to_dict()

    assert payload["status"] == "blocked"
    assert payload["errors"] == ["blocked"]
