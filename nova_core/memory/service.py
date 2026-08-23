"""Core Memory v2 service with policy, permissions, audit, and legacy compatibility."""

from __future__ import annotations

import asyncio
from typing import Any

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.memory.errors import MemoryError, MemoryGovernanceError, MemoryPermissionError, MemoryStoreError
from nova_core.memory.governance import MemoryGovernance
from nova_core.memory.item import MemoryItem
from nova_core.memory.policy import MemoryPolicy
from nova_core.memory.query import MemoryQuery
from nova_core.memory.store import MemoryStore
from nova_core.memory.types import MemoryPrivacyLevel, MemoryRetentionPolicy, MemoryType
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
        policy: MemoryPolicy | None = None,
        governance: MemoryGovernance | None = None,
        permission_engine: PermissionEngine | None = None,
        audit_logger: AuditLogger | None = None,
        event_bus: EventBus | None = None,
        confirmation_provider: ConfirmationProvider | None = None,
        enabled: bool = True,
        audit_reads: bool = True,
        audit_writes: bool = True,
        default_privacy_level: str = MemoryPrivacyLevel.PRIVATE.value,
        default_retention_policy: str = MemoryRetentionPolicy.PERSISTENT.value,
    ) -> None:
        self.store = store
        self.policy = policy or MemoryPolicy()
        self.governance = governance or MemoryGovernance()
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus
        self.confirmation_provider = confirmation_provider or StaticConfirmationProvider(approved=False)
        self.enabled = enabled
        self.audit_reads = audit_reads
        self.audit_writes = audit_writes
        self.default_privacy_level = default_privacy_level
        self.default_retention_policy = default_retention_policy

    def remember(
        self,
        content: str,
        session: SessionIdentity | None = None,
        type: MemoryType | str | None = None,
        sensitivity: MemoryPrivacyLevel | str | None = None,
        tags: list[str] | None = None,
        source: str = "user",
        *,
        memory_type: MemoryType | str | None = None,
        metadata: dict | None = None,
        privacy_level: MemoryPrivacyLevel | str | None = None,
        retention_policy: MemoryRetentionPolicy | str | None = None,
        importance: int = 1,
        owner: str | None = None,
    ) -> MemoryItem:
        item = MemoryItem(
            memory_type=memory_type or type or MemoryType.LONG_TERM,
            content=content,
            metadata=metadata or {},
            tags=tags or [],
            source=source,
            importance=importance,
            privacy_level=privacy_level or sensitivity or self.default_privacy_level,
            retention_policy=retention_policy or self.default_retention_policy,
            owner=owner or (str(session.user_id) if session else None),
        )
        details = self._safe_details(item)
        self._publish(EventType.MEMORY_WRITE_REQUESTED, details)
        try:
            self._ensure_enabled()
            self.governance.validate_for_write(item)
            if not self.policy.can_write(item, session, {"operation": "remember"}):
                raise MemoryPermissionError("Memory policy denied write.")
            self._require_permission(
                session,
                Capability.MEMORY_WRITE,
                item.id,
                details,
                needs_confirmation=self.governance.requires_confirmation(item),
            )
            stored = self.store.add(item)
            if self.audit_writes:
                self._audit(session, "memory_written", AuditDecision.EXECUTED, RiskLevel.HIGH, details)
            self._publish(EventType.MEMORY_WRITTEN, details)
            return stored
        except MemoryError as exc:
            self._audit_failure(session, "memory_write_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def recall(
        self,
        session_or_query: SessionIdentity | str | None = None,
        query: str | None = None,
        type: MemoryType | str | None = None,
        tag: str | None = None,
        *,
        memory_types: list[str] | None = None,
        tags: list[str] | None = None,
        limit: int = 10,
        privacy_level: str | None = None,
        include_archived: bool = False,
    ) -> list[MemoryItem]:
        session = session_or_query if _is_session(session_or_query) else None
        query_text = query if session is not None else (session_or_query if isinstance(session_or_query, str) else query)
        memory_type_filters = list(memory_types or [])
        if type is not None:
            memory_type_filters.append(_value(type))
        tag_filters = list(tags or [])
        if tag is not None:
            tag_filters.append(tag)
        memory_query = MemoryQuery(
            query=query_text or "",
            memory_types=memory_type_filters,
            tags=tag_filters,
            privacy_level=privacy_level,
            limit=limit,
            include_archived=include_archived,
        )
        details = {
            "query_length": len(memory_query.query),
            "memory_types": memory_query.memory_types,
            "tag_count": len(memory_query.tags),
            "limit": memory_query.limit,
        }
        self._publish(EventType.MEMORY_READ_REQUESTED, details)
        try:
            self._ensure_enabled()
            self._require_permission(session, Capability.MEMORY_READ, "memory.recall", details, needs_confirmation=False)
            items = [
                item
                for item in self.store.search(memory_query)
                if self.policy.can_read(item, session, {"operation": "recall"})
            ]
            completed = {**details, "result_count": len(items)}
            if self.audit_reads:
                self._audit(session, "memory_read_completed", AuditDecision.EXECUTED, RiskLevel.MEDIUM, completed)
            self._publish(EventType.MEMORY_READ_COMPLETED, completed)
            return items
        except MemoryError as exc:
            self._audit_failure(session, "memory_read_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def get(self, memory_id: str, identity: SessionIdentity | None = None) -> MemoryItem | None:
        self._ensure_enabled()
        item = self.store.get(memory_id)
        if item is None:
            return None
        if not self.policy.can_read(item, identity, {"operation": "get"}):
            raise MemoryPermissionError("Memory policy denied read.")
        if self.audit_reads:
            self._audit(identity, "memory_read_completed", AuditDecision.EXECUTED, RiskLevel.MEDIUM, {"memory_id": memory_id})
        return item

    def update(self, memory_id: str, identity: SessionIdentity | None = None, **fields: Any) -> MemoryItem:
        self._ensure_enabled()
        current = self.store.get(memory_id)
        if current is None:
            raise MemoryStoreError(f"Memory item not found: {memory_id}")
        candidate = current.model_copy(update=fields)
        if not self.policy.can_write(candidate, identity, {"operation": "update"}):
            raise MemoryPermissionError("Memory policy denied update.")
        updated = self.store.update(memory_id, **fields)
        if self.audit_writes:
            self._audit(identity, "memory_updated", AuditDecision.EXECUTED, RiskLevel.MEDIUM, self._safe_details(updated))
        return updated

    def delete(self, memory_id: str, identity: SessionIdentity | None = None) -> bool:
        self._ensure_enabled()
        item = self.store.get(memory_id)
        if item is not None and not self.policy.can_delete(item, identity, {"operation": "delete"}):
            raise MemoryPermissionError("Memory policy denied delete.")
        deleted = self.store.delete(memory_id)
        if self.audit_writes:
            self._audit(identity, "memory_deleted", AuditDecision.EXECUTED, RiskLevel.HIGH, {"memory_id": memory_id, "deleted": deleted})
        return deleted

    def forget(self, session: SessionIdentity, memory_id: str) -> bool:
        details = {"memory_id": memory_id}
        self._publish(EventType.MEMORY_DELETE_REQUESTED, details)
        try:
            self._ensure_enabled()
            self._require_permission(session, Capability.MEMORY_DELETE, memory_id, details, needs_confirmation=True)
            deleted = self.delete(memory_id, session)
            self._publish(EventType.MEMORY_DELETED, {**details, "deleted": deleted})
            return deleted
        except MemoryError as exc:
            self._audit_failure(session, "memory_delete_failed", details, exc)
            self._publish(EventType.MEMORY_ACTION_FAILED, {**details, "error": str(exc)})
            raise

    def archive(self, memory_id: str, identity: SessionIdentity | None = None) -> MemoryItem | None:
        self._ensure_enabled()
        item = self.store.get(memory_id)
        if item is not None and not self.policy.can_delete(item, identity, {"operation": "archive"}):
            raise MemoryPermissionError("Memory policy denied archive.")
        archived = self.store.archive(memory_id)
        if archived is not None and self.audit_writes:
            self._audit(identity, "memory_archived", AuditDecision.EXECUTED, RiskLevel.MEDIUM, self._safe_details(archived))
        return archived

    def can_use_for_cloud(self, memory_id: str) -> bool:
        item = self.store.get(memory_id)
        if item is None:
            return False
        return self.policy.can_send_to_cloud(item)

    def _ensure_enabled(self) -> None:
        if not self.enabled:
            raise MemoryPermissionError("Memory is disabled.")

    def _require_permission(
        self,
        session: SessionIdentity | None,
        capability: Capability,
        target: str,
        details: dict,
        *,
        needs_confirmation: bool,
    ) -> None:
        if self.permission_engine is None or session is None:
            return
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
        session: SessionIdentity | None,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        if self.audit_logger is None:
            return
        self.audit_logger.log(
            AuditRecord(
                session_id=getattr(session, "session_id", None),
                actor_id=str(getattr(session, "user_id", "memory_service")),
                device_id=getattr(session, "device_id", None),
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )

    def _audit_failure(self, session: SessionIdentity | None, action: str, details: dict, exc: Exception) -> None:
        self._audit(session, action, AuditDecision.DENY, RiskLevel.HIGH, {**details, "error": str(exc)})

    def _publish(self, event_type: EventType | str, payload: dict) -> None:
        if self.event_bus is None:
            return
        asyncio.run(self.event_bus.publish(BaseEvent(source="memory_service", event_type=event_type, payload=payload)))

    def _safe_details(self, item: MemoryItem) -> dict:
        return {
            "memory_id": item.id,
            "memory_type": item.memory_type,
            "privacy_level": item.privacy_level,
            "retention_policy": item.retention_policy,
            "content_length": len(item.content),
            "tag_count": len(item.tags),
            "source": item.source,
        }


def _is_session(value: Any) -> bool:
    return hasattr(value, "session_id") and hasattr(value, "user_id")


def _value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)
