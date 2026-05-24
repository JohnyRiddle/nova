"""Entrypoint for the local-only NOVA server."""

from __future__ import annotations

import asyncio

from nova_core.events import BaseEvent, EventType

from apps.local_server.app import create_app
from apps.local_server.runtime import ServerSecurityError, build_server_runtime, publish_server_started


def main() -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise RuntimeError("Uvicorn is not installed. Install nova-ai[server].") from exc

    try:
        runtime = build_server_runtime()
    except ServerSecurityError as exc:
        # No runtime exists yet, so this failure is intentionally surfaced to the caller.
        raise SystemExit(str(exc)) from exc

    app = create_app(runtime=runtime)
    publish_server_started(runtime)
    url = f"http://{runtime.settings.runtime_api.host}:{runtime.settings.runtime_api.port}"
    print(f"NOVA runtime API node started at {url}")
    uvicorn.run(
        app,
        host=runtime.settings.runtime_api.host,
        port=runtime.settings.runtime_api.port,
        log_level=runtime.settings.logging.level.lower(),
    )


if __name__ == "__main__":
    main()
