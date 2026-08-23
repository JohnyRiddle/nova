"""FastAPI app factory for the local-only NOVA server."""

from __future__ import annotations

from nova_core.config import AppSettings

from apps.local_server.runtime import ServerRuntime, build_server_runtime
from apps.local_server.services.control_service import ControlPanelService
from apps.local_server.services.runtime_service import RuntimeService


LOCAL_CORS_ORIGINS = [
    "http://127.0.0.1:1420",
    "http://localhost:1420",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "tauri://localhost",
    "http://tauri.localhost",
]


def create_app(settings: AppSettings | None = None, runtime: ServerRuntime | None = None):
    try:
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
    except ImportError as exc:
        raise RuntimeError("FastAPI is not installed. Install nova-ai[server].") from exc

    from apps.local_server.routes.chat import router as chat_router
    from apps.local_server.routes.chat_history import router as chat_history_router
    from apps.local_server.routes.control import router as control_router
    from apps.local_server.routes.health import router as health_router
    from apps.local_server.routes.memory_graph import router as memory_graph_router
    from apps.local_server.routes.runtime import router as runtime_router
    from apps.local_server.routes.voice import router as voice_router
    from apps.local_server.routes.web_control import router as web_control_router
    from apps.local_server.routes.web_client import router as web_client_router

    runtime = runtime or build_server_runtime(settings)
    app = FastAPI(title="NOVA Runtime API Node", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=LOCAL_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.state.nova_runtime = runtime
    runtime_service = RuntimeService(runtime)
    app.state.runtime_service = runtime_service
    app.state.control_service = ControlPanelService(runtime_service)
    app.include_router(health_router)
    app.include_router(runtime_router)
    app.include_router(chat_router)
    app.include_router(chat_history_router)
    app.include_router(memory_graph_router)
    app.include_router(voice_router)
    if runtime.settings.control_panel.bind_local_only and runtime.settings.runtime_api.host != "127.0.0.1":
        raise RuntimeError("Runtime Control Panel is local-only in this MVP.")
    if runtime.settings.web_client.bind_local_only and runtime.settings.runtime_api.host != "127.0.0.1":
        raise RuntimeError("NOVA Web Client is local-only in this MVP.")
    app.include_router(control_router)
    app.include_router(web_control_router)
    app.include_router(web_client_router)
    prefix = runtime.settings.runtime_api.api_prefix
    if prefix:
        app.include_router(health_router, prefix=prefix)
        app.include_router(runtime_router, prefix=prefix)
        app.include_router(chat_router, prefix=prefix)
        app.include_router(chat_history_router, prefix=prefix)
        app.include_router(memory_graph_router, prefix=prefix)
        app.include_router(voice_router, prefix=prefix)
        app.include_router(control_router, prefix=prefix)
        app.include_router(web_control_router, prefix=prefix)
        app.include_router(web_client_router, prefix=prefix)
    return app
