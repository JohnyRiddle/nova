"""Memory graph service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from nova_core.config import AppSettings
from nova_core.memory_graph.errors import MemoryGraphDisabledError, MemoryGraphNotFoundError, MemoryGraphValidationError
from nova_core.memory_graph.models import MemoryEdge, MemoryNode
from nova_core.memory_graph.storage import FileMemoryGraphStorage


class MemoryGraphService:
    def __init__(self, storage: FileMemoryGraphStorage, settings: AppSettings) -> None:
        self.storage = storage
        self.settings = settings
        self.storage.initialize()

    @classmethod
    def from_settings(cls, settings: AppSettings) -> "MemoryGraphService":
        graph_dir = Path(settings.memory_graph.graph_dir)
        if not graph_dir.is_absolute():
            graph_dir = Path(settings.nova_home) / graph_dir
        return cls(
            FileMemoryGraphStorage(
                graph_dir,
                max_nodes=settings.memory_graph.max_nodes,
                max_edges=settings.memory_graph.max_edges,
            ),
            settings,
        )

    @property
    def enabled(self) -> bool:
        return self.settings.memory_graph.enabled

    def create_node(self, **kwargs: Any) -> MemoryNode:
        self._ensure_enabled()
        if not self.settings.memory_graph.allow_manual_write:
            raise MemoryGraphDisabledError("Manual memory graph writes are disabled")
        return self.storage.create_node(MemoryNode.create(**kwargs))

    def get_node(self, node_id: str) -> MemoryNode:
        self._ensure_enabled()
        return self.storage.get_node(node_id)

    def list_nodes(
        self,
        *,
        q: str | None = None,
        type: str | None = None,
        tag: str | None = None,
        include_archived: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[MemoryNode]:
        self._ensure_enabled()
        nodes = self.storage.load_nodes()
        if not include_archived:
            nodes = [node for node in nodes if not node.archived]
        if type:
            nodes = [node for node in nodes if node.type == type]
        if tag:
            nodes = [node for node in nodes if tag in node.tags]
        if q:
            needle = q.lower()
            nodes = [
                node
                for node in nodes
                if needle in node.title.lower()
                or needle in node.content.lower()
                or needle in node.type.lower()
                or any(needle in item.lower() for item in node.tags)
            ]
        clamped_limit = max(1, min(limit, 200))
        return nodes[offset : offset + clamped_limit]

    def update_node(self, node_id: str, updates: dict[str, Any]) -> MemoryNode:
        self._ensure_enabled()
        updates = {key: value for key, value in updates.items() if key in {"title", "content", "tags", "confidence", "metadata"}}
        return self.storage.update_node(node_id, updates)

    def delete_node(self, node_id: str) -> bool:
        self._ensure_enabled()
        if not self.settings.memory_graph.allow_delete:
            raise MemoryGraphDisabledError("Memory graph deletion is disabled")
        if self.settings.memory_graph.archive_instead_of_delete:
            self.storage.archive_node(node_id)
            return True
        return self.storage.delete_node(node_id)

    def create_edge(self, **kwargs: Any) -> MemoryEdge:
        self._ensure_enabled()
        source = kwargs["source_node_id"]
        target = kwargs["target_node_id"]
        self.storage.get_node(source)
        self.storage.get_node(target)
        if source == target and kwargs.get("relation") != "relates_to":
            raise MemoryGraphValidationError("Self-edge is only allowed for relates_to")
        return self.storage.create_edge(MemoryEdge.create(**kwargs))

    def list_node_edges(self, node_id: str, include_archived: bool = False) -> list[MemoryEdge]:
        self._ensure_enabled()
        self.storage.get_node(node_id)
        edges = [
            edge
            for edge in self.storage.load_edges()
            if edge.source_node_id == node_id or edge.target_node_id == node_id
        ]
        if not include_archived:
            edges = [edge for edge in edges if not edge.archived]
        return edges

    def delete_edge(self, edge_id: str) -> bool:
        self._ensure_enabled()
        if self.settings.memory_graph.archive_instead_of_delete:
            self.storage.archive_edge(edge_id)
            return True
        return self.storage.delete_edge(edge_id)

    def export_graph(self) -> dict[str, Any]:
        self._ensure_enabled()
        return {
            "nodes": [node.to_dict() for node in self.storage.load_nodes()],
            "edges": [edge.to_dict() for edge in self.storage.load_edges()],
        }

    def stats(self) -> dict[str, Any]:
        self._ensure_enabled()
        nodes = self.storage.load_nodes()
        edges = self.storage.load_edges()
        return {
            "enabled": self.enabled,
            "storage": self.settings.memory_graph.storage,
            "nodes_count": len(nodes),
            "edges_count": len(edges),
            "archived_nodes_count": sum(1 for node in nodes if node.archived),
            "archived_edges_count": sum(1 for edge in edges if edge.archived),
            "graph_dir": str(self.storage.graph_dir),
        }

    def _ensure_enabled(self) -> None:
        if not self.enabled:
            raise MemoryGraphDisabledError("Memory graph is disabled")
