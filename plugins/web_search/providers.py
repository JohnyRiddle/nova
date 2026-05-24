"""Search provider abstractions for the web plugin."""

from __future__ import annotations

import asyncio
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Protocol

from errors import WebSearchProviderError


@dataclass(frozen=True)
class WebSearchResult:
    title: str
    url: str
    snippet: str
    source: str


class WebSearchProvider(Protocol):
    async def search(
        self,
        query: str,
        max_results: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        ...


class MockWebSearchProvider:
    async def search(
        self,
        query: str,
        max_results: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        safe_count = max(1, min(max_results, 3))
        results = [
            WebSearchResult(
                title="NOVA Mock Result",
                url="https://example.com/nova",
                snippet="A safe mock result for local NOVA development.",
                source="mock",
            ),
            WebSearchResult(
                title="Local-First Assistant Notes",
                url="https://example.com/local-first",
                snippet="Mock notes about local-first assistant architecture.",
                source="mock",
            ),
            WebSearchResult(
                title="Plugin Runtime Example",
                url="https://example.com/plugins",
                snippet="Mock information about permission-gated plugin systems.",
                source="mock",
            ),
        ]
        return results[:safe_count]


class DuckDuckGoInstantAnswerProvider:
    async def search(
        self,
        query: str,
        max_results: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        return await asyncio.to_thread(self._search_sync, query, max_results, timeout_seconds)

    def _search_sync(
        self,
        query: str,
        max_results: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        params = urllib.parse.urlencode(
            {"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"}
        )
        url = f"https://api.duckduckgo.com/?{params}"
        request = urllib.request.Request(url, headers={"User-Agent": "NOVA/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise WebSearchProviderError("Search provider unavailable.") from exc

        results: list[WebSearchResult] = []
        abstract_url = payload.get("AbstractURL")
        if payload.get("Heading") and abstract_url:
            results.append(
                WebSearchResult(
                    title=payload["Heading"],
                    url=abstract_url,
                    snippet=payload.get("AbstractText") or "DuckDuckGo instant answer result.",
                    source="duckduckgo",
                )
            )

        for item in payload.get("RelatedTopics", []):
            if len(results) >= max_results:
                break
            if not isinstance(item, dict) or not item.get("FirstURL") or not item.get("Text"):
                continue
            results.append(
                WebSearchResult(
                    title=item["Text"].split(" - ", 1)[0][:120],
                    url=item["FirstURL"],
                    snippet=item["Text"][:240],
                    source="duckduckgo",
                )
            )

        return results[:max_results]


class _DuckDuckGoHTMLParser(HTMLParser):
    pass
