import asyncio

import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.permissions import PermissionDecision, PermissionEngine
from nova_core.plugins import PluginContext, PluginLoader, PluginRegistry, PluginRuntime


class DenyPermissionEngine(PermissionEngine):
    def evaluate(self, **kwargs):
        result = super().evaluate(**kwargs)
        return result.model_copy(update={"decision": PermissionDecision.DENY, "reason": "test deny"})


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_runtime(tmp_path, *, permission_engine=None):
    settings = AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl"))
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    engine = permission_engine or PermissionEngine(audit_logger)
    registry = PluginRegistry(
        capability_registry=engine.registry,
        enabled_plugins=settings.plugins.enabled_plugins,
        disabled_plugins=settings.plugins.disabled_plugins,
    )
    PluginLoader(settings=settings, registry=registry, event_bus=event_bus, audit_logger=audit_logger).load_plugin("example_echo")
    runtime = PluginRuntime(
        registry=registry,
        permission_engine=engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        plugins_enabled=settings.plugins.enabled,
        plugins_path=settings.plugins.plugins_path,
        allow_remote_plugins=settings.plugins.allow_remote_plugins,
    )
    return runtime, session, settings, engine


def test_plugin_command_routes_through_permission_engine(tmp_path) -> None:
    runtime, session, _, engine = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/plugin echo hello", session))

    assert result.success is True
    assert result.output_text == "Echo: hello"
    assert engine.registry.contains("plugin.example_echo.echo")


def test_permission_denial_blocks_plugin(tmp_path) -> None:
    runtime, session, _, _ = make_runtime(tmp_path, permission_engine=DenyPermissionEngine())

    result = asyncio.run(runtime.dispatch("/plugin echo hello", session))

    assert result.success is False
    assert result.error == "PluginPermissionDenied"


def test_audit_does_not_contain_full_args(tmp_path) -> None:
    runtime, session, settings, _ = make_runtime(tmp_path)

    asyncio.run(runtime.dispatch("/plugin echo very secret plugin text", session))

    records = read_jsonl(settings.audit.log_path)
    assert "very secret plugin text" not in str(records)
    assert any(record["action"] == "plugin_command_completed" for record in records)


def test_plugin_list_and_status_work(tmp_path) -> None:
    runtime, session, _, _ = make_runtime(tmp_path)

    listed = asyncio.run(runtime.dispatch("/plugin list", session))
    status = asyncio.run(runtime.dispatch("/plugin status", session))

    assert listed.success is True
    assert "example_echo" in listed.output_text
    assert status.success is True
    assert "Remote plugins disabled: true" in status.output_text


def test_plugin_context_has_no_system_executor(tmp_path) -> None:
    runtime, session, _, _ = make_runtime(tmp_path)
    context = PluginContext(
        session=session,
        event_bus=runtime.event_bus,
        audit_logger=runtime.audit_logger,
        permission_engine=runtime.permission_engine,
    )

    assert not hasattr(context, "system_executor")
