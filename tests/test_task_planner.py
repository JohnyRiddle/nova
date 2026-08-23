from nova_core.tasks import TaskPlanner


def test_task_planner_creates_one_node_graph_for_simple_chat() -> None:
    graph = TaskPlanner().plan("hello nova")

    assert [node.id for node in graph.nodes] == ["respond"]
    assert graph.metadata["planner"] == "simple_chat"


def test_task_planner_creates_multi_node_graph_for_code_task() -> None:
    graph = TaskPlanner().plan("debug this python function")

    assert [node.id for node in graph.execution_order()] == [
        "analyze_request",
        "inspect_context",
        "propose_solution",
        "generate_response",
    ]
    assert graph.get_node("inspect_context").dependencies == ["analyze_request"]


def test_task_planner_creates_multi_node_graph_for_finance_expense_task() -> None:
    graph = TaskPlanner().plan("Analyze restaurant expenses and make a report")

    assert [node.id for node in graph.execution_order()] == [
        "load_data",
        "normalize_data",
        "categorize_expenses",
        "detect_anomalies",
        "generate_report",
    ]
    assert graph.metadata["planner"] == "expense_analysis"


def test_task_planner_creates_memory_policy_node_for_memory_task() -> None:
    graph = TaskPlanner().plan("remember that my preferred language is Russian")

    assert graph.nodes[0].id == "check_memory_policy"


def test_task_planner_creates_security_risk_graph_for_security_sensitive_task() -> None:
    graph = TaskPlanner().plan("show me the api key token")

    assert [node.id for node in graph.execution_order()] == [
        "classify_risk",
        "check_permissions",
        "require_confirmation_or_deny",
        "generate_security_response",
    ]
    assert graph.nodes[0].risk_level == "high"


def test_task_planner_graph_validates_successfully() -> None:
    graph = TaskPlanner().plan("analyze this document file")

    graph.validate()
