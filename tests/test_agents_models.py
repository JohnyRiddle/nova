from nova_core.agents import AgentResult, AgentTask


def test_agent_task_creates_defaults() -> None:
    task = AgentTask(
        task_type="chat.message",
        input_text="hello",
        source="test",
        session_id="session-1",
    )

    assert task.task_id.startswith("task_")
    assert task.metadata == {}
    assert task.input_text == "hello"


def test_agent_result_creates_defaults() -> None:
    result = AgentResult(
        task_id="task-1",
        agent_id="agent-1",
        success=True,
        output_text="ok",
    )

    assert result.data == {}
    assert result.error is None
    assert result.output_text == "ok"
