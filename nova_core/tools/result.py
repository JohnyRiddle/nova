"""Structured tool results."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ToolResult(BaseModel):
    ok: bool
    tool: str
    result: Any = None
    error: str | None = None
