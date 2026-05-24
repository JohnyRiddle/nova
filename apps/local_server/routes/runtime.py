"""Runtime status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.schemas.runtime import RuntimeStatusResponse
from apps.local_server.services.runtime_service import RuntimeService

router = APIRouter()


@router.get("/runtime/status", response_model=RuntimeStatusResponse)
async def runtime_status(service: RuntimeService = Depends(get_runtime_service)) -> RuntimeStatusResponse:
    return await service.status()
