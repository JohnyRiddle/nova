"""Runtime Control Panel API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from apps.local_server.dependencies.control import get_control_service
from apps.local_server.schemas.control import ControlAuditEvent, ControlHealthFull, ControlOverview
from apps.local_server.services.control_service import (
    ControlConfigExposureDisabledError,
    ControlPanelDisabledError,
    ControlPanelService,
)

router = APIRouter(tags=["control"])


def _disabled() -> HTTPException:
    return HTTPException(status_code=404, detail="Runtime Control Panel is disabled")


@router.get("/control/overview", response_model=ControlOverview)
async def control_overview(service: ControlPanelService = Depends(get_control_service)) -> ControlOverview:
    try:
        return ControlOverview.model_validate(await service.overview())
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc


@router.get("/control/config")
async def control_config(service: ControlPanelService = Depends(get_control_service)) -> dict:
    try:
        return service.safe_config()
    except ControlConfigExposureDisabledError as exc:
        raise HTTPException(status_code=403, detail="Control config exposure is disabled") from exc
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc


@router.get("/control/capabilities")
async def control_capabilities(service: ControlPanelService = Depends(get_control_service)) -> list[dict]:
    try:
        return service.capabilities()
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc


@router.get("/control/audit/recent")
async def control_audit_recent(
    limit: int | None = Query(default=None, ge=1, le=1000),
    service: ControlPanelService = Depends(get_control_service),
) -> list[ControlAuditEvent]:
    try:
        return [ControlAuditEvent.model_validate(event) for event in service.recent_audit(limit)]
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc


@router.get("/control/tools")
async def control_tools(service: ControlPanelService = Depends(get_control_service)) -> list[dict]:
    try:
        return service.tools()
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc


@router.get("/control/health/full", response_model=ControlHealthFull)
async def control_health_full(service: ControlPanelService = Depends(get_control_service)) -> ControlHealthFull:
    try:
        return ControlHealthFull.model_validate(await service.full_health())
    except ControlPanelDisabledError as exc:
        raise _disabled() from exc
