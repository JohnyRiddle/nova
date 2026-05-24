"""Browser desktop tools."""

from __future__ import annotations

import webbrowser

from nova_core.permissions import Capability
from nova_core.security import RiskLevel
from nova_core.tools.base import ToolContext
from nova_core.tools.errors import ToolValidationError
from nova_core.tools.result import ToolResult


class OpenUrlTool:
    name = "open_url"
    description = "Open a URL in the local browser."
    capability = Capability.TOOL_OPEN_URL
    risk_level = RiskLevel.MEDIUM

    def execute(self, payload: dict, context: ToolContext) -> ToolResult:
        url = str(payload.get("url", ""))
        if not (url.startswith("https://") or url.startswith("http://")):
            raise ToolValidationError("Only http/https URLs are supported.")
        opened = webbrowser.open(url)
        return ToolResult(ok=bool(opened), tool=self.name, result={"opened": bool(opened)})
