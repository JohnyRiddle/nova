import asyncio

from tests.test_agent_runtime import make_runtime, make_task


def test_system_list_works(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/system list", session)))

    assert result.success is True
    assert "Allowed commands:" in result.output_text


def test_system_status_works(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/system status", session)))

    assert result.success is True
    assert "Arbitrary shell disabled: true" in result.output_text


def test_system_open_app_browser_routes_to_executor(tmp_path, monkeypatch) -> None:
    captured = {}

    class Process:
        pass

    def fake_popen(args, shell):
        captured["args"] = args
        captured["shell"] = shell
        return Process()

    monkeypatch.setattr("nova_core.system.executor.subprocess.Popen", fake_popen)
    runtime, session, _ = make_runtime(tmp_path)
    runtime.context.settings.system.allowed_apps["browser"].command = "browser"
    runtime.context.system_executor.registry.get("app.browser").command = "browser"

    result = asyncio.run(runtime.dispatch(make_task("/system open app browser", session)))

    assert result.success is True
    assert captured["shell"] is False


def test_system_open_url_github_routes_to_executor(tmp_path, monkeypatch) -> None:
    opened = {}
    monkeypatch.setattr("nova_core.system.executor.webbrowser.open", lambda url: opened.setdefault("url", url) or True)
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/system open url github", session)))

    assert result.success is True
    assert opened["url"] == "https://github.com"


def test_unknown_system_command_returns_safe_error(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(make_task("/system open url missing", session)))

    assert result.success is False
    assert result.output_text == "Команда не разрешена или не найдена."
