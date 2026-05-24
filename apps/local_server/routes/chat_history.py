"""Chat session history routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from apps.local_server.dependencies.runtime import get_runtime_service
from apps.local_server.schemas.chat_history import (
    ChatSessionClearResponse,
    ChatSessionCreateRequest,
    ChatSessionCreateResponse,
    ChatSessionDeleteResponse,
    ChatSessionDetailResponse,
    ChatSessionListResponse,
    ChatSessionSummary,
)
from apps.local_server.services.runtime_service import RuntimeService
from nova_core.chat.errors import ChatHistoryError, ChatSessionNotFoundError

router = APIRouter()


def _service(service: RuntimeService):
    chat_history = service.runtime.chat_history_service
    if chat_history is None or not chat_history.enabled:
        raise HTTPException(status_code=404, detail="Chat history is disabled")
    return chat_history


@router.post("/chat/sessions", response_model=ChatSessionCreateResponse)
async def create_chat_session(
    request_body: ChatSessionCreateRequest,
    service: RuntimeService = Depends(get_runtime_service),
) -> ChatSessionCreateResponse:
    try:
        session = _service(service).create_session(title=request_body.title, source="web")
    except ChatHistoryError as exc:
        raise HTTPException(status_code=400, detail="Chat session could not be created safely") from exc
    return ChatSessionCreateResponse(session_id=session.id, title=session.title)


@router.get("/chat/sessions", response_model=ChatSessionListResponse)
async def list_chat_sessions(service: RuntimeService = Depends(get_runtime_service)) -> ChatSessionListResponse:
    sessions = [ChatSessionSummary.model_validate(item) for item in _service(service).list_sessions()]
    return ChatSessionListResponse(sessions=sessions)


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetailResponse)
async def get_chat_session(
    session_id: str,
    service: RuntimeService = Depends(get_runtime_service),
) -> ChatSessionDetailResponse:
    try:
        session = _service(service).get_session(session_id)
    except ChatSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Chat session not found") from exc
    except ChatHistoryError as exc:
        raise HTTPException(status_code=400, detail="Chat session could not be loaded safely") from exc
    return ChatSessionDetailResponse.model_validate(session.to_dict())


@router.delete("/chat/sessions/{session_id}", response_model=ChatSessionDeleteResponse)
async def delete_chat_session(
    session_id: str,
    service: RuntimeService = Depends(get_runtime_service),
) -> ChatSessionDeleteResponse:
    try:
        deleted = _service(service).delete_session(session_id)
    except ChatHistoryError as exc:
        raise HTTPException(status_code=400, detail="Chat session could not be deleted safely") from exc
    return ChatSessionDeleteResponse(session_id=session_id, deleted=deleted)


@router.post("/chat/sessions/{session_id}/clear", response_model=ChatSessionClearResponse)
async def clear_chat_session(
    session_id: str,
    service: RuntimeService = Depends(get_runtime_service),
) -> ChatSessionClearResponse:
    try:
        _service(service).clear_session(session_id)
    except ChatSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Chat session not found") from exc
    except ChatHistoryError as exc:
        raise HTTPException(status_code=400, detail="Chat session could not be cleared safely") from exc
    return ChatSessionClearResponse(session_id=session_id, cleared=True)
