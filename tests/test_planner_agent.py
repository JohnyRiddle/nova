from nova_core.agents import AgentTask, PlannerAgent


def make_task(text: str) -> AgentTask:
    return AgentTask(task_type="chat.message", input_text=text, source="test", session_id="s")


def test_planner_routes_remember() -> None:
    routed = PlannerAgent().route(make_task("/remember hello"))

    assert routed.task_type == "memory.remember"
    assert routed.metadata["content"] == "hello"


def test_planner_routes_recall() -> None:
    routed = PlannerAgent().route(make_task("/recall nova"))

    assert routed.task_type == "memory.recall"
    assert routed.metadata["query"] == "nova"


def test_planner_routes_voice_test() -> None:
    routed = PlannerAgent().route(make_task("/voice test привет"))

    assert routed.task_type == "voice.test"
    assert routed.metadata["text"] == "привет"


def test_planner_routes_voice_stt() -> None:
    routed = PlannerAgent().route(make_task("/voice stt C:/temp/speech.wav"))

    assert routed.task_type == "voice.stt"
    assert routed.metadata["path"] == "C:/temp/speech.wav"


def test_planner_routes_voice_say() -> None:
    routed = PlannerAgent().route(make_task("/voice say hello"))

    assert routed.task_type == "voice.say"
    assert routed.metadata["text"] == "hello"


def test_planner_routes_voice_record() -> None:
    routed = PlannerAgent().route(make_task("/voice record 5"))

    assert routed.task_type == "voice.record"
    assert routed.metadata["seconds"] == "5"


def test_planner_routes_ordinary_text_to_chat_message() -> None:
    routed = PlannerAgent().route(make_task("hello"))

    assert routed.task_type == "chat.message"


def test_planner_routes_plugin_command() -> None:
    routed = PlannerAgent().route(make_task("/plugin echo hello"))

    assert routed.task_type == "plugin.command"
    assert routed.metadata["command"] == "echo hello"
