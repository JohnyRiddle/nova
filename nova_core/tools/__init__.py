"""NOVA desktop tool system."""

from nova_core.tools.base import Tool, ToolContext
from nova_core.tools.registry import ToolRegistry
from nova_core.tools.result import ToolResult
from nova_core.tools.desktop import (
    ListDirectoryTool,
    OpenAppTool,
    OpenUrlTool,
    ReadFileTool,
    RunCommandTool,
    WriteFileTool,
)


def create_default_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for tool in [
        ListDirectoryTool(),
        ReadFileTool(),
        WriteFileTool(),
        OpenUrlTool(),
        OpenAppTool(),
        RunCommandTool(),
    ]:
        registry.register(tool)
    return registry


__all__ = [
    "Tool",
    "ToolContext",
    "ToolRegistry",
    "ToolResult",
    "create_default_tool_registry",
]
