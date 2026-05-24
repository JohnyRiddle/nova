"""File-backed memory graph storage."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from nova_core.memory_graph.errors import MemoryGraphNotFoundError, MemoryGraphStorageError, MemoryGraphValidationError
from nova_core.memory_graph.models import MemoryEdge, MemoryNode, utc_now

NODE_ID_RE = re.compile(r"^mem_node_[a-f0-9]{32}$")
EDGE_ID_RE = re.compile(r"^mem_edge_[a-f0-9]{32}$")


class FileMemoryGraphStorage:
    def __init__(self, graph_dir: Path, *, max_nodes: int = 10000, max_edges: int = 50000) -> None:
        self.graph_dir = Path(graph_dir)
        self.max_nodes = max_nodes
        self.max_edges = max_edges
        self.nodes_path = self.graph_dir / "nodes.json"
        self.edges_path = self.graph_dir / "edges.json"
        self.index_path = self.graph_dir / "index.json"

    def initialize(self) -> None:
        self.graph_dir.mkdir(parents=True, exist_ok=True)
        if not self.nodes_path.exists():
            self._write_json(self.nodes_path, {"nodes": []})
        if not self.edges_path.exists():
            self._write_json(self.edges_path, {"edges": []})
        if not self.index_path.exists():
            self._write_json(self.index_path, {"version": 1})

    def load_nodes(self) -> list[MemoryNode]:
        data = self._read_json(self.nodes_path, "nodes")
        return [MemoryNode.from_dict(item) for item in data.get("nodes", [])]

    def load_edges(self) -> list[MemoryEdge]:
        data = self._read_json(self.edges_path, "edges")
        return [MemoryEdge.from_dict(item) for item in data.get("edges", [])]

    def save_nodes(self, nodes: list[MemoryNode]) -> None:
        self._write_json(self.nodes_path, {"nodes": [node.to_dict() for node in nodes]})

    def save_edges(self, edges: list[MemoryEdge]) -> None:
        self._write_json(self.edges_path, {"edges": [edge.to_dict() for edge in edges]})

    def create_node(self, node: MemoryNode) -> MemoryNode:
        self._validate_node_id(node.id)
        nodes = self.load_nodes()
        if len(nodes) >= self.max_nodes:
            raise MemoryGraphValidationError("Memory graph node limit reached")
        nodes.append(node)
        self.save_nodes(nodes)
        return node

    def get_node(self, node_id: str) -> MemoryNode:
        self._validate_node_id(node_id)
        for node in self.load_nodes():
            if node.id == node_id:
                return node
        raise MemoryGraphNotFoundError("Memory node not found")

    def update_node(self, node_id: str, updates: dict[str, Any]) -> MemoryNode:
        self._validate_node_id(node_id)
        nodes = self.load_nodes()
        for node in nodes:
            if node.id == node_id:
                for field in ("title", "content", "tags", "confidence", "metadata"):
                    if field in updates and updates[field] is not None:
                        setattr(node, field, updates[field])
                node.updated_at = utc_now()
                self.save_nodes(nodes)
                return node
        raise MemoryGraphNotFoundError("Memory node not found")

    def archive_node(self, node_id: str) -> MemoryNode:
        self._validate_node_id(node_id)
        nodes = self.load_nodes()
        target: MemoryNode | None = None
        for node in nodes:
            if node.id == node_id:
                node.archived = True
                node.updated_at = utc_now()
                target = node
        if target is None:
            raise MemoryGraphNotFoundError("Memory node not found")
        edges = self.load_edges()
        for edge in edges:
            if edge.source_node_id == node_id or edge.target_node_id == node_id:
                edge.archived = True
                edge.updated_at = utc_now()
        self.save_nodes(nodes)
        self.save_edges(edges)
        return target

    def delete_node(self, node_id: str) -> bool:
        self._validate_node_id(node_id)
        nodes = self.load_nodes()
        kept = [node for node in nodes if node.id != node_id]
        if len(kept) == len(nodes):
            raise MemoryGraphNotFoundError("Memory node not found")
        edges = [
            edge
            for edge in self.load_edges()
            if edge.source_node_id != node_id and edge.target_node_id != node_id
        ]
        self.save_nodes(kept)
        self.save_edges(edges)
        return True

    def create_edge(self, edge: MemoryEdge) -> MemoryEdge:
        self._validate_edge_id(edge.id)
        edges = self.load_edges()
        if len(edges) >= self.max_edges:
            raise MemoryGraphValidationError("Memory graph edge limit reached")
        edges.append(edge)
        self.save_edges(edges)
        return edge

    def archive_edge(self, edge_id: str) -> MemoryEdge:
        self._validate_edge_id(edge_id)
        edges = self.load_edges()
        for edge in edges:
            if edge.id == edge_id:
                edge.archived = True
                edge.updated_at = utc_now()
                self.save_edges(edges)
                return edge
        raise MemoryGraphNotFoundError("Memory edge not found")

    def delete_edge(self, edge_id: str) -> bool:
        self._validate_edge_id(edge_id)
        edges = self.load_edges()
        kept = [edge for edge in edges if edge.id != edge_id]
        if len(kept) == len(edges):
            raise MemoryGraphNotFoundError("Memory edge not found")
        self.save_edges(kept)
        return True

    def _read_json(self, path: Path, expected_key: str) -> dict[str, Any]:
        self.initialize()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise MemoryGraphStorageError(f"Memory graph file is corrupted: {path.name}") from exc
        if not isinstance(data, dict) or not isinstance(data.get(expected_key), list):
            raise MemoryGraphStorageError(f"Memory graph file has invalid shape: {path.name}")
        return data

    def _write_json(self, path: Path, data: dict[str, Any]) -> None:
        self.graph_dir.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)

    def _validate_node_id(self, node_id: str) -> None:
        if not NODE_ID_RE.match(str(node_id)):
            raise MemoryGraphValidationError("Unsafe memory node id")

    def _validate_edge_id(self, edge_id: str) -> None:
        if not EDGE_ID_RE.match(str(edge_id)):
            raise MemoryGraphValidationError("Unsafe memory edge id")
