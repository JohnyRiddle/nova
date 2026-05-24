"""Safe desktop file tools."""

from __future__ import annotations

from pathlib import Path

from nova_core.permissions import Capability
from nova_core.security import RiskLevel
from nova_core.tools.base import ToolContext
from nova_core.tools.errors import ToolValidationError
from nova_core.tools.result import ToolResult


def _allowed(path: Path, roots: list[Path]) -> Path:
    resolved = path.expanduser().resolve()
    for root in roots:
        allowed_root = root.expanduser().resolve()
        if resolved == allowed_root or allowed_root in resolved.parents:
            return resolved
    raise ToolValidationError("Path is outside allowed directories.")


def _allowed_roots(context: ToolContext) -> list[Path]:
    return context.settings.tools.allowed_directories or [Path(context.settings.nova_home) / "workspace"]


class ListDirectoryTool:
    name = "list_directory"
    description = "List files inside an allowed directory."
    capability = Capability.TOOL_LIST_DIRECTORY
    risk_level = RiskLevel.LOW

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        path = _allowed(Path(payload.get("path", "")), _allowed_roots(context))
        if not path.is_dir():
            raise ToolValidationError("Path is not a directory.")
        return ToolResult(ok=True, tool=self.name, result=sorted(item.name for item in path.iterdir()))


class ReadFileTool:
    name = "read_file"
    description = "Read a UTF-8 file inside an allowed directory."
    capability = Capability.TOOL_READ_FILE
    risk_level = RiskLevel.MEDIUM

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        path = _allowed(Path(payload.get("path", "")), _allowed_roots(context))
        if not path.is_file():
            raise ToolValidationError("Path is not a file.")
        return ToolResult(ok=True, tool=self.name, result=path.read_text(encoding="utf-8"))


class WriteFileTool:
    name = "write_file"
    description = "Write a UTF-8 file inside an allowed directory."
    capability = Capability.TOOL_WRITE_FILE
    risk_level = RiskLevel.HIGH

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        path = _allowed(Path(payload.get("path", "")), _allowed_roots(context))
        content = str(payload.get("content", ""))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return ToolResult(ok=True, tool=self.name, result={"bytes": len(content.encode("utf-8"))})
