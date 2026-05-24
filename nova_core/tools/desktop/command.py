"""Restricted local command tool."""

from __future__ import annotations

import subprocess

from nova_core.permissions import Capability
from nova_core.security import RiskLevel
from nova_core.tools.base import ToolContext
from nova_core.tools.errors import ToolValidationError
from nova_core.tools.result import ToolResult


class RunCommandTool:
    name = "run_command"
    description = "Run an allowlisted command without shell."
    capability = Capability.TOOL_RUN_COMMAND
    risk_level = RiskLevel.HIGH

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        command_id = str(payload.get("command_id", "")).lower()
        command = context.settings.tools.allowed_commands.get(command_id)
        if not command:
            raise ToolValidationError("Command is not allowlisted.")
        completed = subprocess.run(command, shell=False, capture_output=True, text=True, timeout=30)
        return ToolResult(
            ok=completed.returncode == 0,
            tool=self.name,
            result={"return_code": completed.returncode, "stdout": completed.stdout[:4000], "stderr": completed.stderr[:1000]},
        )
