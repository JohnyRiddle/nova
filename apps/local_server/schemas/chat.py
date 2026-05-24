"""Chat endpoint schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    source: str = "runtime_api"
    session_id: str | None = None

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be empty")
        return value


class ChatResponse(BaseModel):
    success: bool
    response: str
    task_id: str
    agent_id: str
    error: str | None = None
    session_id: str | None = None
    text: str | None = None
    metadata: dict = {}
    memory: dict = {}
