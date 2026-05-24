"""Application desktop tools."""

from __future__ import annotations

import subprocess

from nova_core.permissions import Capability
from nova_core.security import RiskLevel
from nova_core.tools.base import ToolContext
from nova_core.tools.errors import ToolValidationError
from nova_core.tools.result import ToolResult


class OpenAppTool:
    name = "open_app"
    description = "Open an allowlisted app."
    capability = Capability.TOOL_OPEN_APP
    risk_level = RiskLevel.MEDIUM

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        app_id = str(payload.get("app_id", "")).lower()
        app = context.settings.system.allowed_apps.get(app_id)
        if app is None:
            raise ToolValidationError("App is not allowlisted.")
        subprocess.Popen([app.command, *app.args], shell=False)
        return ToolResult(ok=True, tool=self.name, result={"app_id": app_id})
