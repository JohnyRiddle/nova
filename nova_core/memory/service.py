"""Memory service with permission, governance, audit, and events."""

from __future__ import annotations

import asyncio

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.memory.errors import MemoryError, MemoryPermissionError
from nova_core.memory.governance import MemoryGovernance
from nova_core.memory.models import MemoryItem, MemorySensitivity, MemoryType
from nova_core.memory.store import MemoryStore
from nova_core.permissions import (
    ActorKind,
    Capability,
    ConfirmationFlow,
    ConfirmationProvider,
    PermissionDecision,
    PermissionEngine,
    StaticConfirmationProvider,
)
from nova_core.security import RiskLevel


SAFE_MEMORY_ERROR_MESSAGE = "NOVA не смогла выполнить операцию с памятью."


class MemoryService:
    def __init__(
        self,
        *,
        store: MemoryStore,
        governance: MemoryGovernance,
        permission_engine: PermissionEngine,
        audit_logger: AuditLogger,
        event_bus: EventBus,
        confirmation_provider: ConfirmationProvider | None = None,
        enabled: bool = True,
    ) -> None:
        self.store = store
        self.governance = governance
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus
        self.confirmation_provider = confirmation_provider or StaticConfirmationProvider(approved=False)
        self.enabled = enabled

    def remember(
        self,
        content: str,
        session: SessionIdentity,
        type: MemoryType = MemoryType.NOTE,
        sensitivity: MemorySensitivity = MemorySensitivity.PRIVATE,
        tags: list[str] | None = None,
        source: str = "user",
    ) -> MemoryItem:
        item = MemoryItem(
            type=type,
            sensitivity=sensitivity,
            content=content,
            tags=tags or [],
            source=source,
            created_by=str(session.user_id),
        )
        details = self.governance.safe_details(item)
        self._publish(EventType.MEMORY_WRITE_REQUESTED, details)
        try:
            self._ensure_enabled()
            self.governance.validate_for_write(item)
            self._require_permission(
                session,
                Capability.MEMORY_WRITE,
                item.memory_id,
                details,
                needs_confirmation=self.governance.requires_confirmation(item),
            )
            stored = self.store.add(item)
            self._audit(session, "memory_written", AuditDecision.EXECUTED, RiskLevel.HIGH, details)
            self._publish(EventType.MEMORY_WRITTEN, details)
            return stored
        except MemoryError as exc:
            self._audit_failure(session, "memory_write_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def recall(
        self,
        session: SessionIdentity,
        query: str | None = None,
        type: MemoryType | None = None,
        tag: str | None = None,
    ) -> list[MemoryItem]:
        details = {
            "query_length": len(query or ""),
            "type": type,
            "tag": tag,
        }
        self._publish(EventType.MEMORY_READ_REQUESTED, details)
        try:
            self._ensure_enabled()
            self._require_permission(
                session,
                Capability.MEMORY_READ,
                "memory.recall",
                details,
                needs_confirmation=False,
            )
            items = self.store.list(type=type, tag=tag)
            if query:
                lowered = query.lower()
                items = [item for item in items if lowered in item.content.lower()]
            completed = {**details, "result_count": len(items)}
            self._audit(session, "memory_read_completed", AuditDecision.EXECUTED, RiskLevel.MEDIUM, completed)
            self._publish(EventType.MEMORY_READ_COMPLETED, completed)
            return items
        except MemoryError as exc:
            self._audit_failure(session, "memory_read_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def forget(
        self,
        session: SessionIdentity,
        memory_id: str,
    ) -> bool:
        details = {"memory_id": memory_id}
        self._publish(EventType.MEMORY_DELETE_REQUESTED, details)
        try:
            self._ensure_enabled()
            self._require_permission(
                session,
                Capability.MEMORY_DELETE,
                memory_id,
                details,
                needs_confirmation=True,
            )
            deleted = self.store.delete(memory_id)
            completed = {**details, "deleted": deleted}
            self._audit(session, "memory_deleted", AuditDecision.EXECUTED, RiskLevel.HIGH, completed)
            self._publish(EventType.MEMORY_DELETED, completed)
            return deleted
        except MemoryError as exc:
            self._audit_failure(session, "memory_delete_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def _ensure_enabled(self) -> None:
        if not self.enabled:
            raise MemoryPermissionError("Memory is disabled.")

    def _require_permission(
        self,
        session: SessionIdentity,
        capability: Capability,
        target: str,
        details: dict,
        *,
        needs_confirmation: bool,
    ) -> None:
        result = self.permission_engine.evaluate(
            actor_id=str(session.user_id),
            trust_level=session.trust_level,
            capability=capability,
            actor_kind=ActorKind.USER,
            target=target,
            context=details,
            agent_capabilities={capability},
        )
        decision = result.decision
        if decision is PermissionDecision.REQUIRE_CONFIRMATION or needs_confirmation:
            decision = ConfirmationFlow(self.confirmation_provider, self.audit_logger).resolve(result)
        if decision is not PermissionDecision.ALLOW:
            self._publish(EventType.MEMORY_ACTION_DENIED, {**details, "capability": capability})
            raise MemoryPermissionError(f"Memory action denied: {capability}")

    def _audit(
        self,
        session: SessionIdentity,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        self.audit_logger.log(
            AuditRecord(
                session_id=session.session_id,
                actor_id=str(session.user_id),
                device_id=session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )

    def _audit_failure(
        self,
        session: SessionIdentity,
        action: str,
        details: dict,
        exc: Exception,
    ) -> None:
        self._audit(
            session,
            action,
            AuditDecision.DENY,
            RiskLevel.HIGH,
            {**details, "error": str(exc)},
        )

    def _publish(self, event_type: EventType | str, payload: dict) -> None:
        asyncio.run(
            self.event_bus.publish(BaseEvent(source="memory_service", event_type=event_type, payload=payload))
        )
