"""Keyword-based Memory Graph recall."""

from __future__ import annotations

import re
from dataclasses import dataclass

from nova_core.config import AppSettings
from nova_core.memory_graph.models import MemoryNode
from nova_core.memory_graph.service import MemoryGraphService


@dataclass
class MemoryRecallResult:
    nodes: list[MemoryNode]
    context_block: str

    @property
    def used(self) -> bool:
        return bool(self.nodes)

    def metadata(self) -> dict:
        return {
            "used": self.used,
            "nodes": [
                {
                    "id": node.id,
                    "type": node.type,
                    "title": node.title,
                }
                for node in self.nodes
            ],
        }


class MemoryRecallService:
    def __init__(self, *, settings: AppSettings, memory_graph_service: MemoryGraphService) -> None:
        self.settings = settings
        self.memory_graph_service = memory_graph_service

    def recall(self, message: str) -> MemoryRecallResult:
        if not self.settings.memory_recall.enabled or not self.memory_graph_service.enabled:
            return MemoryRecallResult(nodes=[], context_block="")
        terms = self._terms(message)
        if not terms:
            return MemoryRecallResult(nodes=[], context_block="")
        include_types = set(self.settings.memory_recall.include_types)
        candidates = [
            node
            for node in self.memory_graph_service.list_nodes(include_archived=False, limit=200)
            if node.type in include_types and not node.archived
        ]
        ranked = sorted(
            ((self._score(node, terms), node) for node in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        nodes = [node for score, node in ranked if score > 0][: self.settings.memory_recall.max_nodes]
        return MemoryRecallResult(nodes=nodes, context_block=self.format_context(nodes))

    def format_context(self, nodes: list[MemoryNode]) -> str:
        if not nodes:
            return ""
        lines = ["Relevant saved memory:"]
        for node in nodes:
            content = " ".join(node.content.split())
            lines.append(f"- [{node.type}] {node.title}: {content}")
        context = "\n".join(lines)
        max_chars = self.settings.memory_recall.max_context_chars
        return context[:max_chars].rstrip()

    def inject_context(self, message: str, result: MemoryRecallResult) -> str:
        if not result.used:
            return message
        return f"{result.context_block}\n\nUser message:\n{message}"

    def _terms(self, message: str) -> list[str]:
        min_chars = self.settings.memory_recall.min_query_chars
        terms = re.findall(r"[\wА-Яа-яЁё-]+", message.lower())
        return sorted({term for term in terms if len(term) >= min_chars})

    def _score(self, node: MemoryNode, terms: list[str]) -> int:
        haystacks = [
            node.title.lower(),
            node.content.lower(),
            node.type.lower(),
            " ".join(node.tags).lower(),
        ]
        score = 0
        for term in terms:
            for index, haystack in enumerate(haystacks):
                if term in haystack:
                    score += 4 if index == 0 else 2 if index == 3 else 1
        return score
