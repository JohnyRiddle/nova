"""Chat history API schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ChatSessionCreateRequest(BaseModel):
    title: str | None = None


class ChatSessionCreateResponse(BaseModel):
    session_id: str
    title: str


class ChatMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: str
    metadata: dict[str, Any] = {}


class ChatSessionSummary(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


class ChatSessionListResponse(BaseModel):
    sessions: list[ChatSessionSummary]


class ChatSessionDetailResponse(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ChatMessageResponse]
    metadata: dict[str, Any] = {}


class ChatSessionDeleteResponse(BaseModel):
    session_id: str
    deleted: bool


class ChatSessionClearResponse(BaseModel):
    session_id: str
    cleared: bool
