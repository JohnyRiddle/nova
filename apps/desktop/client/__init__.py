"""Desktop runtime client adapters."""

from __future__ import annotations

from apps.desktop.client.base import DesktopRuntimeClient, RuntimeClientResponse, RuntimeClientStatus
from apps.desktop.client.in_process import InProcessRuntimeClient
from apps.desktop.client.server import FallbackRuntimeClient, ServerRuntimeClient


def create_desktop_runtime_client(settings, runtime) -> DesktopRuntimeClient:
    """Create the configured desktop runtime client.

    The desktop can be a thin server client in production while retaining an
    in-process client for tests, offline development, and safe fallback.
    """

    in_process = InProcessRuntimeClient(runtime)
    mode = (settings.desktop.runtime_mode or "in_process").strip().lower()
    if mode == "server":
        server = ServerRuntimeClient(
            base_url=settings.desktop.server_base_url,
            timeout_seconds=settings.desktop.request_timeout_seconds,
        )
        return FallbackRuntimeClient(
            primary=server,
            fallback=in_process,
            fallback_enabled=settings.desktop.fallback_to_in_process,
        )
    return in_process


__all__ = [
    "DesktopRuntimeClient",
    "FallbackRuntimeClient",
    "InProcessRuntimeClient",
    "RuntimeClientResponse",
    "RuntimeClientStatus",
    "ServerRuntimeClient",
    "create_desktop_runtime_client",
]
