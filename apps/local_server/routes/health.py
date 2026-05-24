"""Health endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.services.runtime_service import RuntimeService


router = APIRouter()


@router.get("/health")
async def health(service: RuntimeService = Depends(get_runtime_service)) -> dict:
    return await service.health()
