"""Desktop runtime client contracts and DTOs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class RuntimeClientResponse:
    text: str
    provider: str | None = None
    model: str | None = None
    mode: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeClientStatus:
    available: bool
    mode: str
    runtime: dict[str, Any] = field(default_factory=dict)
    llm: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class DesktopRuntimeClient(Protocol):
    async def send_message(self, message: str) -> RuntimeClientResponse:
        ...

    async def get_status(self) -> RuntimeClientStatus:
        ...
