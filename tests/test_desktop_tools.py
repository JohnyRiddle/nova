import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, ToolsSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.permissions import PermissionEngine
from nova_core.permissions.confirmation import StaticConfirmationProvider
from nova_core.tools import ToolContext, create_default_tool_registry


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_context(tmp_path, *, confirmation=True, allowed_commands=None):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        tools=ToolsSettings(
            allowed_directories=[workspace],
            allowed_commands=allowed_commands or {},
        ),
    )
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    context = ToolContext(
        session=session,
        settings=settings,
        permission_engine=PermissionEngine(audit_logger),
        audit_logger=audit_logger,
        event_bus=EventBus(),
        confirmation_provider=StaticConfirmationProvider(approved=confirmation),
    )
    return context, workspace, settings


def test_tool_registration() -> None:
    registry = create_default_tool_registry()

    names = {tool.name for tool in registry.list_tools()}

    assert {"list_directory", "read_file", "write_file", "open_url", "open_app", "run_command"} <= names


def test_safe_file_read(tmp_path) -> None:
    context, workspace, _ = make_context(tmp_path)
    file_path = workspace / "note.txt"
    file_path.write_text("hello", encoding="utf-8")

    result = create_default_tool_registry().execute("read_file", {"path": str(file_path)}, context)

    assert result.ok is True
    assert result.result == "hello"


def test_safe_file_write_with_confirmation(tmp_path) -> None:
    context, workspace, settings = make_context(tmp_path, confirmation=True)
    file_path = workspace / "note.txt"

    result = create_default_tool_registry().execute(
        "write_file",
        {"path": str(file_path), "content": "hello"},
        context,
    )

    records = read_jsonl(settings.audit.log_path)
    assert result.ok is True
    assert file_path.read_text(encoding="utf-8") == "hello"
    assert any(record["action"] == "tool_call_completed" for record in records)


def test_write_file_denied_without_confirmation(tmp_path) -> None:
    context, workspace, _ = make_context(tmp_path, confirmation=False)
    file_path = workspace / "note.txt"

    result = create_default_tool_registry().execute(
        "write_file",
        {"path": str(file_path), "content": "hello"},
        context,
    )

    assert result.ok is False
    assert result.error == "ToolPermissionDenied"


def test_file_outside_allowed_directory_rejected(tmp_path) -> None:
    context, _, _ = make_context(tmp_path, confirmation=True)
    outside = tmp_path / "outside.txt"

    result = create_default_tool_registry().execute(
        "write_file",
        {"path": str(outside), "content": "nope"},
        context,
    )

    assert result.ok is False
    assert result.error == "ToolValidationError"


def test_blocked_command_execution(tmp_path) -> None:
    context, _, _ = make_context(tmp_path, confirmation=True)

    result = create_default_tool_registry().execute("run_command", {"command_id": "missing"}, context)

    assert result.ok is False
    assert result.error == "ToolValidationError"


def test_confirmed_command_execution(tmp_path) -> None:
    context, _, _ = make_context(
        tmp_path,
        confirmation=True,
        allowed_commands={"python_version": ["python", "--version"]},
    )

    result = create_default_tool_registry().execute("run_command", {"command_id": "python_version"}, context)

    assert result.ok is True
    assert result.result["return_code"] == 0


def test_audit_events_for_tools(tmp_path) -> None:
    context, workspace, settings = make_context(tmp_path)
    file_path = workspace / "note.txt"
    file_path.write_text("hello", encoding="utf-8")

    create_default_tool_registry().execute("read_file", {"path": str(file_path)}, context)

    records = read_jsonl(settings.audit.log_path)
    assert any(record["action"] == "tool_call_requested" for record in records)
    assert any(record["action"] == "tool_call_completed" for record in records)
