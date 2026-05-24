import asyncio
from pathlib import Path

import jsonlines
import pytest

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, PluginsSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.permissions import PermissionEngine
from nova_core.plugins import PluginLoader, PluginRegistry, PluginRuntime
from tests.test_agent_runtime import make_runtime as make_agent_runtime, make_task


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_web_runtime(tmp_path):
    settings = AppSettings(
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        plugins=PluginsSettings(
            plugins_path=Path("plugins"),
            enabled_plugins=["web_search"],
        ),
    )
    device = DeviceIdentityStore(tmp_path / "device.json").load_or_create()
    session = SessionManager().start_session(device)
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    permission_engine = PermissionEngine(audit_logger)
    registry = PluginRegistry(
        capability_registry=permission_engine.registry,
        enabled_plugins=settings.plugins.enabled_plugins,
    )
    PluginLoader(
        settings=settings,
        registry=registry,
        event_bus=event_bus,
        audit_logger=audit_logger,
    ).load_plugin("web_search")
    runtime = PluginRuntime(
        registry=registry,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
        plugins_enabled=settings.plugins.enabled,
        plugins_path=settings.plugins.plugins_path,
        allow_remote_plugins=settings.plugins.allow_remote_plugins,
    )
    return runtime, session, settings, permission_engine


def test_web_manifest_loads_and_capability_registered(tmp_path) -> None:
    runtime, _, _, engine = make_web_runtime(tmp_path)

    assert runtime.registry.get("web_search") is not None
    assert engine.registry.contains("plugin.web_search.search")
    assert engine.registry.contains("plugin.web_search.status")
    assert engine.registry.contains("plugin.web_search.summarize")


def test_web_status_works(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web status", session))

    assert result.success is True
    assert "Provider: mock" in result.output_text
    assert "Open URLs allowed: false" in result.output_text
    assert "Downloads allowed: false" in result.output_text


def test_web_search_empty_query_rejected(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web search", session))

    assert result.success is False
    assert result.error == "WebSearchValidationError"


def test_web_search_too_long_rejected(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(f"/web search {'x' * 301}", session))

    assert result.success is False
    assert result.error == "WebSearchValidationError"


def test_mock_provider_returns_results(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web search latest ollama release", session))

    assert result.success is True
    assert "Web results:" in result.output_text
    assert "NOVA Mock Result" in result.output_text
    assert "https://example.com/nova" in result.output_text
    assert "A safe mock result" in result.output_text


def test_provider_errors_are_safe(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)
    plugin = runtime.registry.get("web_search")
    provider_error = plugin.__class__._search.__globals__["WebSearchProviderError"]

    class BrokenProvider:
        async def search(self, query, max_results, timeout_seconds):
            raise provider_error("boom")

    plugin.provider = BrokenProvider()

    result = asyncio.run(runtime.dispatch("/web search nova", session))

    assert result.success is False
    assert result.output_text == "Web search failed safely."
    assert result.error == "WebSearchProviderError"


def test_audit_does_not_store_raw_query(tmp_path) -> None:
    runtime, session, settings, _ = make_web_runtime(tmp_path)

    asyncio.run(runtime.dispatch("/web search super secret query", session))

    records = read_jsonl(settings.audit.log_path)
    assert "super secret query" not in str(records)
    assert any(record["action"] == "web_search_completed" for record in records)
    assert any(record["details"].get("query_length") for record in records)


def test_command_routes_through_plugin_runtime(tmp_path) -> None:
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web search nova", session))

    assert result.success is True
    assert result.plugin_id == "web_search"


def test_no_url_opening_or_downloads_occur(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("webbrowser.open", lambda url: (_ for _ in ()).throw(AssertionError("should not open")))
    runtime, session, _, _ = make_web_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web search nova", session))

    assert result.success is True


def test_web_command_routes_through_agent_runtime(tmp_path) -> None:
    runtime, session, _ = make_agent_runtime(tmp_path)
    loader = PluginLoader(
        settings=runtime.context.settings,
        registry=runtime.context.plugin_runtime.registry,
        event_bus=runtime.context.event_bus,
        audit_logger=runtime.context.audit_logger,
    )
    loader.load_plugin("web_search")

    result = asyncio.run(runtime.dispatch(make_task("/web search nova", session)))

    assert result.success is True
    assert "Web results:" in result.output_text
