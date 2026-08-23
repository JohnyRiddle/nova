import asyncio

from nova_core.tasks import TaskExecutor, TaskGraph, TaskNode, TaskNodeResult


def test_task_executor_executes_nodes_in_dependency_order() -> None:
    seen: list[str] = []

    async def handler(node, context):
        seen.append(node.id)
        return TaskNodeResult(
            node_id=node.id,
            task_type=node.task_type,
            agent=node.agent,
            success=True,
            output_text=f"{node.id} done",
            data={"output": f"{node.id} output"},
        )

    graph = TaskGraph(
        original_request="make report",
        nodes=[TaskNode(id="load_data"), TaskNode(id="generate_report", dependencies=["load_data"])],
    )

    result = asyncio.run(TaskExecutor(handler=handler).execute(graph))

    assert result.status == "completed"
    assert seen == ["load_data", "generate_report"]


def test_task_executor_returns_completed_task_result() -> None:
    graph = TaskGraph(original_request="single", nodes=[TaskNode(id="respond", task_type="chat")])

    result = asyncio.run(TaskExecutor().execute(graph))

    assert result.status == "completed"
    assert result.success is True


def test_task_executor_returns_failed_or_partial_task_result_on_node_failure() -> None:
    async def handler(node, context):
        return TaskNodeResult(
            node_id=node.id,
            task_type=node.task_type,
            agent=node.agent,
            success=False,
            output_text="failed",
            error="boom",
        )

    graph = TaskGraph(
        original_request="broken",
        nodes=[TaskNode(id="first"), TaskNode(id="second", dependencies=["first"])],
    )

    result = asyncio.run(TaskExecutor(handler=handler).execute(graph))

    assert result.status == "failed"
    assert result.errors == ["boom"]


def test_task_executor_does_not_crash_without_orchestrator() -> None:
    graph = TaskGraph(original_request="single", nodes=[TaskNode(id="respond")])

    result = asyncio.run(TaskExecutor().execute(graph))

    assert result.status == "completed"
    assert result.node_results[0].data["output"]["message"] == "Executed locally without orchestrator"


def test_task_executor_supports_audit_logger_if_provided() -> None:
    class FakeAuditLogger:
        def __init__(self):
            self.records = []

        def log(self, record):
            self.records.append(record)

    logger = FakeAuditLogger()
    graph = TaskGraph(original_request="single", nodes=[TaskNode(id="respond")])

    asyncio.run(TaskExecutor(audit_logger=logger).execute(graph))

    assert [record.action for record in logger.records] == ["task_node_started", "task_node_completed"]


def test_task_executor_can_call_orchestrator_per_node() -> None:
    class FakeClassification:
        def model_dump(self):
            return {"task_type": "chat"}

    class FakeRouting:
        def model_dump(self):
            return {"provider": "local", "decision": "allow"}

    class FakeOrchestrator:
        def __init__(self):
            self.prompts: list[str] = []

        async def orchestrate(self, prompt, *, session=None, source="task_graph"):
            self.prompts.append(prompt)
            return type(
                "FakeResult",
                (),
                {
                    "agent": "general_agent",
                    "success": True,
                    "output_text": "orchestrated",
                    "routing": FakeRouting(),
                    "classification": FakeClassification(),
                    "error": None,
                },
            )()

    orchestrator = FakeOrchestrator()
    graph = TaskGraph(original_request="single", nodes=[TaskNode(id="respond", task_type="chat")])

    result = asyncio.run(TaskExecutor(orchestrator=orchestrator).execute(graph))

    assert result.status == "completed"
    assert result.summary == "orchestrated"
    assert "Step: respond" in orchestrator.prompts[0]
