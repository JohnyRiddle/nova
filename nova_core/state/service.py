"""High-level state, backup, and recovery service."""

from __future__ import annotations

from typing import Any

from nova_core.audit import AuditDecision, AuditRecord
from nova_core.security import RiskLevel
from nova_core.state.backup import BackupManager
from nova_core.state.integrity import StateIntegrityChecker
from nova_core.state.models import RuntimeStateSnapshot
from nova_core.state.recovery import RecoveryManager
from nova_core.state.store import StateStore


class StateService:
    def __init__(
        self,
        *,
        store: StateStore,
        backup_manager: BackupManager,
        recovery_manager: RecoveryManager,
        integrity_checker: StateIntegrityChecker,
        audit_logger=None,
        runtime_context: dict[str, Any] | None = None,
        enabled: bool = True,
        max_backups: int = 10,
    ) -> None:
        self.store = store
        self.backup_manager = backup_manager
        self.recovery_manager = recovery_manager
        self.integrity_checker = integrity_checker
        self.audit_logger = audit_logger
        self.runtime_context = runtime_context or {}
        self.enabled = enabled
        self.max_backups = max_backups

    def create_snapshot(self, snapshot_type: str = "manual") -> RuntimeStateSnapshot | None:
        if not self.enabled:
            return None
        snapshot = self._build_snapshot(snapshot_type)
        saved = self.store.save_snapshot(snapshot)
        self._audit("state_snapshot_created", {"snapshot_id": saved.id, "snapshot_type": snapshot_type})
        return saved

    def restore(self, snapshot_id: str) -> RuntimeStateSnapshot | None:
        if not self.enabled:
            return None
        snapshot = self.recovery_manager.recover_snapshot(snapshot_id)
        self._audit("state_snapshot_restored", {"snapshot_id": snapshot_id, "restored": snapshot is not None})
        return snapshot

    def recover(self) -> RuntimeStateSnapshot | None:
        if not self.enabled:
            return None
        pre = self.create_snapshot("pre_recovery")
        snapshot = self.recovery_manager.recover_latest_valid_state()
        memory_report = self.recovery_manager.attempt_memory_repair()
        self._audit(
            "state_recovery_completed",
            {
                "pre_recovery_snapshot": pre.id if pre else None,
                "used_snapshot": snapshot.id if snapshot else None,
                **memory_report,
            },
        )
        return snapshot

    def health_check(self) -> dict:
        if not self.enabled:
            return {"enabled": False, "healthy": True, "integrity": {"valid": True, "errors": [], "warnings": [], "checked_files": 0}}
        integrity = self.integrity_checker.generate_integrity_report()
        return {
            "enabled": True,
            "healthy": integrity["valid"],
            "latest_snapshot": self.store.get_latest_snapshot().id if self.store.get_latest_snapshot() else None,
            "backup_count": len(self.store.list_snapshots()),
            "recovery_available": self.store.get_latest_snapshot() is not None,
            "integrity": integrity,
        }

    def get_runtime_summary(self) -> dict:
        latest = self.store.get_latest_snapshot() if self.enabled else None
        return {
            "state_enabled": self.enabled,
            "latest_snapshot": latest.id if latest else None,
            "backup_count": len(self.store.list_snapshots()) if self.enabled else 0,
            "recovery_available": latest is not None,
            "integrity_status": self.integrity_checker.generate_integrity_report() if self.enabled else {"valid": True},
        }

    def cleanup_old_backups(self) -> list[str]:
        if not self.enabled:
            return []
        deleted = self.backup_manager.rotate_backups(self.max_backups)
        self._audit("state_backups_rotated", {"deleted": deleted, "max_backups": self.max_backups})
        return deleted

    def _build_snapshot(self, snapshot_type: str) -> RuntimeStateSnapshot:
        context = self.runtime_context
        snapshot = RuntimeStateSnapshot(
            runtime_version=str(context.get("runtime_version", "unknown")),
            memory_summary=dict(context.get("memory_summary", {})),
            active_tasks=list(context.get("active_tasks", [])),
            config_summary=dict(context.get("config_summary", {})),
            metadata=dict(context.get("metadata", {})),
            snapshot_type=snapshot_type,
        )
        snapshot.integrity_hash = self.integrity_checker.compute_hash(snapshot)
        return snapshot

    def _audit(self, action: str, details: dict) -> None:
        if self.audit_logger is None:
            return
        self.audit_logger.log(
            AuditRecord(
                actor_id="state_service",
                action=action,
                risk_level=RiskLevel.LOW,
                decision=AuditDecision.EXECUTED,
                details=details,
            )
        )
