from nova_core.tasks import TaskNode


def test_task_node_default_status_is_pending() -> None:
    node = TaskNode(id="respond")

    assert node.status == "pending"


def test_task_node_dependencies_default_to_empty_list() -> None:
    node = TaskNode(id="respond")

    assert node.dependencies == []


def test_task_node_to_dict_uses_core_fields() -> None:
    node = TaskNode(id="respond", task_type="chat", required_capability="chat")

    payload = node.to_dict()

    assert payload["id"] == "respond"
    assert payload["required_capability"] == "chat"
