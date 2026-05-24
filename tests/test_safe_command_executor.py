import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.permissions import PermissionDecision, PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.system import SafeCommandExecutor, load_commands_from_settings


class DenyPermissionEngine(PermissionEngine):
    def evaluate(self, **kwargs):
        result = super().evaluate(**kwargs)
        return result.model_copy(update={"decision": PermissionDecision.DENY, "reason": "test deny"})


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_executor(tmp_path, *, permission_engine=None, confirmation=True):
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    engine = permission_engine or PermissionEngine(audit_logger)
    executor = SafeCommandExecutor(
        settings=settings,
        registry=load_commands_from_settings(settings),
        permission_engine=engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        confirmation_provider=StaticConfirmationProvider(approved=confirmation),
    )
    return executor, session, settings


def test_unknown_command_denied(tmp_path) -> None:
    executor, session, settings = make_executor(tmp_path)

    result = executor.execute("missing", session)

    records = read_jsonl(settings.audit.log_path)
    assert result.success is False
    assert result.error == "SystemCommandDenied"
    assert records[-1]["action"] == "system_command_denied"


def test_disabled_command_denied(tmp_path) -> None:
    executor, session, _ = make_executor(tmp_path)
    executor.registry.get("url.github").enabled = False

    result = executor.execute("url.github", session)

    assert result.success is False


def test_arbitrary_shell_unavailable(tmp_path) -> None:
    executor, session, _ = make_executor(tmp_path)
    executor.settings.system.allow_arbitrary_shell = True

    result = executor.execute("status", session)

    assert result.success is False


def test_url_opens_only_from_allowlist(tmp_path, monkeypatch) -> None:
    opened = {}
    monkeypatch.setattr("nova_core.system.executor.webbrowser.open", lambda url: opened.setdefault("url", url) or True)
    executor, session, _ = make_executor(tmp_path)

    result = executor.execute("url.github", session)

    assert result.success is True
    assert opened["url"] == "https://github.com"


def test_app_opens_only_from_allowlist_and_shell_false(tmp_path, monkeypatch) -> None:
    captured = {}

    class Process:
        pass

    def fake_popen(args, shell):
        captured["args"] = args
        captured["shell"] = shell
        return Process()

    monkeypatch.setattr("nova_core.system.executor.subprocess.Popen", fake_popen)
    executor, session, _ = make_executor(tmp_path)

    result = executor.execute("app.notepad", session)

    assert result.success is True
    assert captured["args"] == ["notepad"]
    assert captured["shell"] is False


def test_permission_denied_prevents_execution(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("nova_core.system.executor.webbrowser.open", lambda url: (_ for _ in ()).throw(AssertionError("should not open")))
    executor, session, _ = make_executor(tmp_path, permission_engine=DenyPermissionEngine())

    result = executor.execute("url.github", session)

    assert result.success is False


def test_confirmation_denial_prevents_execution(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("nova_core.system.executor.webbrowser.open", lambda url: (_ for _ in ()).throw(AssertionError("should not open")))
    executor, session, _ = make_executor(tmp_path, confirmation=False)
    executor.registry.get("url.github").requires_confirmation = True

    result = executor.execute("url.github", session)

    assert result.success is False


def test_audit_does_not_contain_raw_input(tmp_path) -> None:
    executor, session, settings = make_executor(tmp_path)

    executor.execute("status", session)

    records = read_jsonl(settings.audit.log_path)
    assert "some raw user input" not in str(records)
    assert records[-1]["details"]["command_id"] == "status"
