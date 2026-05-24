"""Agent runtime models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from nova_core.audit import AuditLogger
from nova_core.config import AppSettings
from nova_core.events import EventBus
from nova_core.identity import SessionIdentity
from nova_core.llm import LLMService
from nova_core.memory import MemoryService
from nova_core.permissions import ConfirmationFlow, PermissionEngine
from nova_core.voice import VoicePipeline


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentTask(BaseModel):
    task_id: str = Field(default_factory=lambda: f"task_{uuid4().hex[:12]}")
    task_type: str
    input_text: str
    source: str = "user"
    session_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class AgentResult(BaseModel):
    task_id: str
    agent_id: str
    success: bool
    output_text: str
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


@dataclass
class AgentContext:
    session: SessionIdentity
    settings: AppSettings
    event_bus: EventBus
    audit_logger: AuditLogger
    permission_engine: PermissionEngine
    llm_service: LLMService
    memory_service: MemoryService
    voice_pipeline: VoicePipeline
    system_executor: Any = None
    plugin_runtime: Any = None
    microphone_recorder: Any = None
    memory_recall_service: Any = None
    confirmation_flow: ConfirmationFlow | None = None
