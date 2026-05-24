import asyncio

from tests.test_agent_runtime import make_runtime, make_task


def test_plugin_list_works_through_agent_runtime(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/plugin list", session)))

    assert result.success is True
    assert "example_echo" in result.output_text


def test_plugin_status_works_through_agent_runtime(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/plugin status", session)))

    assert result.success is True
    assert "Remote plugins disabled: true" in result.output_text


def test_plugin_echo_works_through_agent_runtime(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/plugin echo hello", session)))

    assert result.success is True
    assert result.output_text == "Echo: hello"
