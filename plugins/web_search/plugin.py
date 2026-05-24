"""Safe web search plugin."""

from __future__ import annotations

from typing import Any

from nova_core.audit import AuditDecision, AuditRecord
from nova_core.config import WebSettings
from nova_core.events import BaseEvent, EventType
from nova_core.llm.service import SAFE_LLM_ERROR_MESSAGE
from nova_core.plugins.base import PluginContext, PluginResult
from nova_core.plugins.manifest import PluginManifest
from nova_core.security import RiskLevel

from errors import WebSearchProviderError, WebSearchValidationError
from providers import DuckDuckGoInstantAnswerProvider, MockWebSearchProvider, WebSearchProvider


MAX_QUERY_LENGTH = 300


class WebSearchPlugin:
    def __init__(self, manifest: PluginManifest, settings: WebSettings | None = None) -> None:
        self.manifest = manifest
        self.settings = settings or WebSettings()
        self.provider = self._build_provider(self.settings.provider)

    async def handle(self, command: str, args: str, context: PluginContext) -> PluginResult:
        if command == "/web status":
            return self._status()
        if command == "/web search":
            return await self._search(args, context)
        if command == "/web summarize":
            return await self._summarize(args, context)
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command=command,
            success=False,
            output_text="Unknown web command.",
            error="UnknownWebCommand",
        )

    def _status(self) -> PluginResult:
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command="/web status",
            success=True,
            output_text="\n".join(
                [
                    f"Web enabled: {str(self.settings.enabled).lower()}",
                    f"Provider: {self.settings.provider}",
                    f"Max results: {self.settings.max_results}",
                    f"Summarize enabled: {str(self.settings.summarize_enabled).lower()}",
                    f"Open URLs allowed: {str(self.settings.allow_open_urls).lower()}",
                    f"Downloads allowed: {str(self.settings.allow_downloads).lower()}",
                ]
            ),
            data={
                "enabled": self.settings.enabled,
                "provider": self.settings.provider,
                "max_results": self.settings.max_results,
                "summarize_enabled": self.settings.summarize_enabled,
                "allow_open_urls": self.settings.allow_open_urls,
                "allow_downloads": self.settings.allow_downloads,
            },
        )

    async def _search(self, query: str, context: PluginContext) -> PluginResult:
        try:
            self._validate_query(query)
        except WebSearchValidationError as exc:
            return PluginResult(
                plugin_id=self.manifest.plugin_id,
                command="/web search",
                success=False,
                output_text=str(exc),
                error=exc.__class__.__name__,
                data={"query_length": len(query)},
            )

        await context.event_bus.publish(
            BaseEvent(
                source="web_search_plugin",
                event_type=EventType.WEB_SEARCH_STARTED,
                payload=self._safe_details(query),
            )
        )
        self._audit(context, "web_search_started", AuditDecision.CREATED, self._safe_details(query))

        try:
            results = await self.provider.search(
                query=query,
                max_results=self.settings.max_results,
                timeout_seconds=self.settings.timeout_seconds,
            )
        except WebSearchProviderError as exc:
            details = {**self._safe_details(query), "error_category": exc.__class__.__name__}
            await context.event_bus.publish(
                BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SEARCH_FAILED, payload=details)
            )
            self._audit(context, "web_search_failed", AuditDecision.DENY, details, RiskLevel.MEDIUM)
            return PluginResult(
                plugin_id=self.manifest.plugin_id,
                command="/web search",
                success=False,
                output_text="Web search failed safely.",
                error=exc.__class__.__name__,
                data=details,
            )

        details = {**self._safe_details(query), "result_count": len(results), "success": True}
        await context.event_bus.publish(
            BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SEARCH_COMPLETED, payload=details)
        )
        self._audit(context, "web_search_completed", AuditDecision.EXECUTED, details)
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command="/web search",
            success=True,
            output_text=self._format_results(results),
            data={"result_count": len(results), "provider": self.settings.provider},
        )

    async def _summarize(self, query: str, context: PluginContext) -> PluginResult:
        try:
            self._validate_query(query)
            if not self.settings.summarize_enabled:
                raise WebSearchValidationError("Web summarization is disabled.")
            if context.llm_service is None:
                raise WebSearchValidationError("LLM service is not available.")
        except WebSearchValidationError as exc:
            return PluginResult(
                plugin_id=self.manifest.plugin_id,
                command="/web summarize",
                success=False,
                output_text=str(exc),
                error=exc.__class__.__name__,
                data={"query_length": len(query)},
            )

        started_details = self._summarize_details(query)
        await context.event_bus.publish(
            BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SUMMARIZE_STARTED, payload=started_details)
        )
        self._audit(context, "web_summarize_started", AuditDecision.CREATED, started_details)

        try:
            results = await self.provider.search(
                query=query,
                max_results=self.settings.summarize_max_results,
                timeout_seconds=self.settings.timeout_seconds,
            )
        except WebSearchProviderError as exc:
            details = {**started_details, "error_category": exc.__class__.__name__}
            await context.event_bus.publish(
                BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SUMMARIZE_FAILED, payload=details)
            )
            self._audit(context, "web_summarize_failed", AuditDecision.DENY, details)
            return PluginResult(
                plugin_id=self.manifest.plugin_id,
                command="/web summarize",
                success=False,
                output_text="Web summarization failed safely.",
                error=exc.__class__.__name__,
                data=details,
            )

        prompt = self._build_summary_prompt(query, results)
        llm_provider = context.llm_service.settings.llm.provider
        summary = await context.llm_service.generate_response(
            prompt,
            context.session,
            context={
                "source": "web_search_plugin",
                "query_length": len(query),
                "result_count": len(results),
                "provider": self.settings.provider,
                "llm_provider": llm_provider,
            },
        )
        if summary == SAFE_LLM_ERROR_MESSAGE:
            details = {
                **started_details,
                "result_count": len(results),
                "llm_provider": llm_provider,
                "error_category": "LLMResponseFailed",
            }
            await context.event_bus.publish(
                BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SUMMARIZE_FAILED, payload=details)
            )
            self._audit(context, "web_summarize_failed", AuditDecision.DENY, details)
            return PluginResult(
                plugin_id=self.manifest.plugin_id,
                command="/web summarize",
                success=False,
                output_text="Web summarization failed safely.",
                error="LLMResponseFailed",
                data=details,
            )

        details = {
            **started_details,
            "result_count": len(results),
            "llm_provider": llm_provider,
            "summary_length": len(summary),
            "success": True,
        }
        await context.event_bus.publish(
            BaseEvent(source="web_search_plugin", event_type=EventType.WEB_SUMMARIZE_COMPLETED, payload=details)
        )
        self._audit(context, "web_summarize_completed", AuditDecision.EXECUTED, details)
        return PluginResult(
            plugin_id=self.manifest.plugin_id,
            command="/web summarize",
            success=True,
            output_text=self._format_summary(summary, results),
            data={
                "result_count": len(results),
                "provider": self.settings.provider,
                "llm_provider": llm_provider,
                "summary_length": len(summary),
            },
        )

    def _validate_query(self, query: str) -> None:
        if not self.settings.enabled:
            raise WebSearchValidationError("Web search is disabled.")
        if not query.strip():
            raise WebSearchValidationError("Search query is required.")
        if len(query) > MAX_QUERY_LENGTH:
            raise WebSearchValidationError("Search query is too long.")
        if self.settings.allow_open_urls or self.settings.allow_downloads:
            raise WebSearchValidationError("Opening URLs and downloads are disabled in MVP.")

    def _format_results(self, results: list[Any]) -> str:
        if not results:
            return "Web results: none"
        lines = ["Web results:"]
        for index, result in enumerate(results, start=1):
            lines.append(f"{index}. {result.title} - {result.url}")
            lines.append(f"   {result.snippet}")
        return "\n".join(lines)

    def _build_summary_prompt(self, query: str, results: list[Any]) -> str:
        lines = [
            "You are NOVA. Summarize the following web search results.",
            "Use only the provided titles, snippets and URLs.",
            "Do not invent facts.",
            "If the results are insufficient, say that clearly.",
            "",
            f"Query length: {len(query)}",
            f"Provider: {self.settings.provider}",
            "Results:",
        ]
        for index, result in enumerate(results[: self.settings.summarize_max_results], start=1):
            snippet = result.snippet[: self.settings.summarize_max_snippet_chars]
            lines.extend(
                [
                    f"{index}. Title: {result.title}",
                    f"   URL: {result.url}",
                    f"   Snippet: {snippet}",
                ]
            )
        return "\n".join(lines)

    def _format_summary(self, summary: str, results: list[Any]) -> str:
        lines = ["Краткое резюме:", "", summary.strip(), "", "Источники:"]
        for index, result in enumerate(results[: self.settings.summarize_max_results], start=1):
            if self.settings.summarize_include_urls:
                lines.append(f"{index}. {result.title} - {result.url}")
            else:
                lines.append(f"{index}. {result.title}")
        return "\n".join(lines)

    def _build_provider(self, provider_name: str) -> WebSearchProvider:
        if provider_name == "mock":
            return MockWebSearchProvider()
        if provider_name in {"duckduckgo", "ddg"}:
            return DuckDuckGoInstantAnswerProvider()
        raise WebSearchProviderError("Unknown web provider.")

    def _safe_details(self, query: str) -> dict[str, Any]:
        return {
            "query_length": len(query),
            "provider": self.settings.provider,
            "max_results": self.settings.max_results,
            "allow_open_urls": self.settings.allow_open_urls,
            "allow_downloads": self.settings.allow_downloads,
        }

    def _summarize_details(self, query: str) -> dict[str, Any]:
        return {
            "query_length": len(query),
            "provider": self.settings.provider,
            "max_results": self.settings.summarize_max_results,
            "max_snippet_chars": self.settings.summarize_max_snippet_chars,
            "include_urls": self.settings.summarize_include_urls,
        }

    def _audit(
        self,
        context: PluginContext,
        action: str,
        decision: AuditDecision,
        details: dict[str, Any],
        risk_level: RiskLevel = RiskLevel.MEDIUM,
    ) -> None:
        context.audit_logger.log(
            AuditRecord(
                session_id=context.session.session_id,
                actor_id=str(context.session.user_id),
                device_id=context.session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )
