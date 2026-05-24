"""Minimal browser chat client for NOVA Runtime API."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.services.runtime_service import RuntimeService

router = APIRouter(tags=["web-client"])


def _ensure_enabled(service: RuntimeService) -> None:
    if not service.runtime.settings.web_client.enabled:
        raise HTTPException(status_code=404, detail="NOVA Web Client is disabled")


def _static_path(filename: str) -> Path:
    return Path(__file__).parents[1] / "static" / "web" / filename


@router.get("/web", response_class=HTMLResponse)
async def web_client_page(service: RuntimeService = Depends(get_runtime_service)) -> HTMLResponse:
    _ensure_enabled(service)
    path = _static_path("index.html")
    if not path.exists():
        raise HTTPException(status_code=404, detail="NOVA Web Client page not found")
    html = path.read_text(encoding="utf-8").replace("__NOVA_WEB_TITLE__", service.runtime.settings.web_client.title)
    return HTMLResponse(html)


@router.get("/web/web.css")
async def web_client_css(service: RuntimeService = Depends(get_runtime_service)) -> Response:
    _ensure_enabled(service)
    path = _static_path("web.css")
    if not path.exists():
        raise HTTPException(status_code=404, detail="NOVA Web Client stylesheet not found")
    return Response(path.read_text(encoding="utf-8"), media_type="text/css")


@router.get("/web/web.js")
async def web_client_js(service: RuntimeService = Depends(get_runtime_service)) -> Response:
    _ensure_enabled(service)
    path = _static_path("web.js")
    if not path.exists():
        raise HTTPException(status_code=404, detail="NOVA Web Client script not found")
    settings = service.runtime.settings.web_client
    script = path.read_text(encoding="utf-8")
    script = script.replace("__MAX_MESSAGE_CHARS__", str(settings.max_message_chars))
    script = script.replace("__REQUEST_TIMEOUT_SECONDS__", str(settings.request_timeout_seconds))
    script = script.replace("__SHOW_RUNTIME_STATUS__", "true" if settings.show_runtime_status else "false")
    script = script.replace("__SHOW_CONTROL_LINK__", "true" if settings.show_control_link else "false")
    return Response(script, media_type="application/javascript")


@router.get("/web/manifest.webmanifest")
async def web_client_manifest(service: RuntimeService = Depends(get_runtime_service)) -> Response:
    _ensure_enabled(service)
    path = _static_path("manifest.webmanifest")
    if not path.exists():
        raise HTTPException(status_code=404, detail="NOVA Web Client manifest not found")
    return Response(path.read_text(encoding="utf-8"), media_type="application/manifest+json")


@router.get("/web/icon.svg")
async def web_client_icon(service: RuntimeService = Depends(get_runtime_service)) -> Response:
    _ensure_enabled(service)
    path = _static_path("icon.svg")
    if not path.exists():
        raise HTTPException(status_code=404, detail="NOVA Web Client icon not found")
    return Response(path.read_text(encoding="utf-8"), media_type="image/svg+xml")
