import asyncio
from pathlib import Path
from types import SimpleNamespace

import jsonlines

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings, AuditSettings, LLMSettings, PluginsSettings
from nova_core.events import EventBus
from nova_core.identity import DeviceIdentityStore, SessionManager
from nova_core.llm import LLMService
from nova_core.llm.errors import LLMProviderError
from nova_core.permissions import PermissionEngine
from nova_core.plugins import PluginLoader, PluginRegistry, PluginRuntime


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


class RecordingLLMService:
    def __init__(self, settings: AppSettings, *, response: str = "Summary from limited results.") -> None:
        self.settings = settings
        self.response = response
        self.prompts: list[str] = []
        self.contexts: list[dict] = []

    async def generate_response(self, prompt, session, context=None):
        self.prompts.append(prompt)
        self.contexts.append(context or {})
        return self.response


class FailingLLMService(RecordingLLMService):
    async def generate_response(self, prompt, session, context=None):
        self.prompts.append(prompt)
        self.contexts.append(context or {})
        from nova_core.llm.service import SAFE_LLM_ERROR_MESSAGE

        return SAFE_LLM_ERROR_MESSAGE


class RecordingProvider:
    def __init__(self) -> None:
        self.calls = []

    async def search(self, query, max_results, timeout_seconds):
        self.calls.append(
            {
                "query": query,
                "max_results": max_results,
                "timeout_seconds": timeout_seconds,
            }
        )
        return [
            SimpleNamespace(
                title="NOVA Result",
                url="https://example.com/nova",
                snippet="NOVA is a local-first assistant platform.",
                source="mock",
            ),
            SimpleNamespace(
                title="Plugin Result",
                url="https://example.com/plugin",
                snippet="Plugins are permission-gated extensions.",
                source="mock",
            ),
        ]


class BrokenProvider:
    def __init__(self, error_type) -> None:
        self.error_type = error_type

    async def search(self, query, max_results, timeout_seconds):
        raise self.error_type("provider down")


def make_runtime(tmp_path, *, llm_service=None, settings=None):
    settings = settings or AppSettings(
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
        llm_service=llm_service or RecordingLLMService(settings),
    )
    return runtime, session, settings


def test_web_summarize_registered_in_manifest(tmp_path) -> None:
    runtime, _, _ = make_runtime(tmp_path)
    plugin = runtime.registry.get("web_search")

    commands = {command.command for command in plugin.manifest.commands}

    assert "/web summarize" in commands


def test_web_summarize_empty_query_rejected(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch("/web summarize", session))

    assert result.success is False
    assert result.error == "WebSearchValidationError"


def test_web_summarize_too_long_query_rejected(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)

    result = asyncio.run(runtime.dispatch(f"/web summarize {'x' * 301}", session))

    assert result.success is False
    assert result.error == "WebSearchValidationError"


def test_web_summarize_calls_search_provider_and_llm_with_limited_context(tmp_path) -> None:
    settings = AppSettings(
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        plugins=PluginsSettings(plugins_path=Path("plugins"), enabled_plugins=["web_search"]),
    )
    llm = RecordingLLMService(settings)
    runtime, session, _ = make_runtime(tmp_path, llm_service=llm, settings=settings)
    plugin = runtime.registry.get("web_search")
    provider = RecordingProvider()
    plugin.provider = provider

    result = asyncio.run(runtime.dispatch("/web summarize latest nova release", session))

    assert result.success is True
    assert provider.calls[0]["query"] == "latest nova release"
    assert provider.calls[0]["max_results"] == settings.web.summarize_max_results
    assert len(llm.prompts) == 1
    assert "Use only the provided titles, snippets and URLs." in llm.prompts[0]
    assert "NOVA Result" in llm.prompts[0]
    assert "https://example.com/nova" in llm.prompts[0]
    assert llm.contexts[0]["query_length"] == len("latest nova release")
    assert "latest nova release" not in str(llm.contexts[0])


def test_web_summarize_result_includes_summary_and_source_urls(tmp_path) -> None:
    llm = RecordingLLMService(
        AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl")),
        response="NOVA appears in the provided mock results.",
    )
    runtime, session, _ = make_runtime(tmp_path, llm_service=llm)
    runtime.registry.get("web_search").provider = RecordingProvider()

    result = asyncio.run(runtime.dispatch("/web summarize nova", session))

    assert result.success is True
    assert "Краткое резюме:" in result.output_text
    assert "NOVA appears" in result.output_text
    assert "Источники:" in result.output_text
    assert "https://example.com/nova" in result.output_text


def test_web_summarize_audit_does_not_store_raw_query_prompt_or_summary(tmp_path) -> None:
    llm = RecordingLLMService(
        AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl")),
        response="Sensitive summary body",
    )
    runtime, session, settings = make_runtime(tmp_path, llm_service=llm)
    runtime.registry.get("web_search").provider = RecordingProvider()

    asyncio.run(runtime.dispatch("/web summarize secret product roadmap", session))

    records = read_jsonl(settings.audit.log_path)
    serialized = str(records)
    assert "secret product roadmap" not in serialized
    assert "You are NOVA. Summarize" not in serialized
    assert "NOVA is a local-first assistant platform." not in serialized
    assert "Sensitive summary body" not in serialized
    assert any(record["action"] == "web_summarize_completed" for record in records)


def test_cloud_llm_denied_when_allow_cloud_false(tmp_path) -> None:
    settings = AppSettings(
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        plugins=PluginsSettings(plugins_path=Path("plugins"), enabled_plugins=["web_search"]),
        llm=LLMSettings(provider="openai", allow_cloud=False),
    )
    audit_logger = AuditLogger(settings.audit.log_path)
    event_bus = EventBus()
    permission_engine = PermissionEngine(audit_logger)
    llm_service = LLMService(
        settings=settings,
        permission_engine=permission_engine,
        audit_logger=audit_logger,
        event_bus=event_bus,
    )
    runtime, session, _ = make_runtime(tmp_path, llm_service=llm_service, settings=settings)
    runtime.event_bus = event_bus
    runtime.registry.get("web_search").provider = RecordingProvider()

    result = asyncio.run(runtime.dispatch("/web summarize nova", session))

    assert result.success is False
    assert result.error == "LLMResponseFailed"
    assert result.output_text == "Web summarization failed safely."


def test_provider_failure_returns_safe_error(tmp_path) -> None:
    runtime, session, _ = make_runtime(tmp_path)
    plugin = runtime.registry.get("web_search")
    plugin.provider = BrokenProvider(plugin.__class__._search.__globals__["WebSearchProviderError"])

    result = asyncio.run(runtime.dispatch("/web summarize nova", session))

    assert result.success is False
    assert result.output_text == "Web summarization failed safely."
    assert result.error == "WebSearchProviderError"


def test_llm_failure_returns_safe_error(tmp_path) -> None:
    llm = FailingLLMService(AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl")))
    runtime, session, _ = make_runtime(tmp_path, llm_service=llm)
    runtime.registry.get("web_search").provider = RecordingProvider()

    result = asyncio.run(runtime.dispatch("/web summarize nova", session))

    assert result.success is False
    assert result.output_text == "Web summarization failed safely."
    assert result.error == "LLMResponseFailed"


def test_no_url_opening_page_scraping_or_memory_auto_save(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("webbrowser.open", lambda url: (_ for _ in ()).throw(AssertionError("should not open")))
    llm = RecordingLLMService(AppSettings(audit=AuditSettings(log_path=tmp_path / "audit.jsonl")))
    runtime, session, _ = make_runtime(tmp_path, llm_service=llm)
    runtime.registry.get("web_search").provider = RecordingProvider()

    result = asyncio.run(runtime.dispatch("/web summarize nova", session))

    assert result.success is True
    assert runtime.memory_service is None
