"""Chat endpoint routed through RuntimeService."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.schemas.chat import ChatRequest, ChatResponse
from apps.local_server.services.runtime_service import RuntimeService


router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request_body: ChatRequest,
    service: RuntimeService = Depends(get_runtime_service),
) -> ChatResponse:
    try:
        return await service.chat(request_body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="NOVA API request failed safely.") from exc
