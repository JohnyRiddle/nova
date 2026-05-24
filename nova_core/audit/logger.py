"""Append-only JSON Lines audit logger."""

from __future__ import annotations

import asyncio
from pathlib import Path
from threading import Lock

import jsonlines

from nova_core.audit.models import AuditRecord
from nova_core.security.risk import RiskLevel


class AuditLogger:
    """Writes audit records as JSONL."""

    def __init__(self, path: str | Path, enabled: bool = True) -> None:
        self.path = Path(path)
        self.enabled = enabled
        self._lock = Lock()

    def log(self, record: AuditRecord) -> None:
        if not self.enabled:
            return

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            with jsonlines.open(self.path, mode="a") as writer:
                writer.write(record.model_dump(mode="json"))

    async def alog(self, record: AuditRecord) -> None:
        await asyncio.to_thread(self.log, record)

    def log_permission_check(
        self,
        *,
        actor_id: str,
        action: str,
        decision: str,
        risk_level: RiskLevel = RiskLevel.LOW,
        details: dict | None = None,
    ) -> None:
        self.log(
            AuditRecord(
                actor_id=actor_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details or {},
            )
        )
