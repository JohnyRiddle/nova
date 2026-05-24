"""Minimal plain HTML Runtime Control Panel."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response

from apps.local_server.dependencies.control import get_control_service
from apps.local_server.services.control_service import ControlPanelDisabledError, ControlPanelService

router = APIRouter(tags=["control"])


@router.get("/control", response_class=HTMLResponse)
async def control_page(service: ControlPanelService = Depends(get_control_service)) -> HTMLResponse:
    try:
        service._ensure_enabled()
    except ControlPanelDisabledError as exc:
        raise HTTPException(status_code=404, detail="Runtime Control Panel is disabled") from exc
    index_path = Path(__file__).parents[1] / "static" / "control" / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Control panel page not found")
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@router.get("/control/control.css")
async def control_css(service: ControlPanelService = Depends(get_control_service)) -> Response:
    try:
        service._ensure_enabled()
    except ControlPanelDisabledError as exc:
        raise HTTPException(status_code=404, detail="Runtime Control Panel is disabled") from exc
    path = Path(__file__).parents[1] / "static" / "control" / "control.css"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Control panel stylesheet not found")
    return Response(path.read_text(encoding="utf-8"), media_type="text/css")


@router.get("/control/control.js")
async def control_js(service: ControlPanelService = Depends(get_control_service)) -> Response:
    try:
        service._ensure_enabled()
    except ControlPanelDisabledError as exc:
        raise HTTPException(status_code=404, detail="Runtime Control Panel is disabled") from exc
    path = Path(__file__).parents[1] / "static" / "control" / "control.js"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Control panel script not found")
    return Response(path.read_text(encoding="utf-8"), media_type="application/javascript")
