"""Local backup snapshot manager."""

from __future__ import annotations

from typing import Callable

from nova_core.state.models import RuntimeStateSnapshot
from nova_core.state.store import StateStore


SnapshotFactory = Callable[[str], RuntimeStateSnapshot]


class BackupManager:
    def __init__(self, store: StateStore, snapshot_factory: SnapshotFactory | None = None) -> None:
        self.store = store
        self.snapshot_factory = snapshot_factory or (lambda snapshot_type: RuntimeStateSnapshot(snapshot_type=snapshot_type))

    def create_backup(self, snapshot_type: str = "manual") -> RuntimeStateSnapshot:
        snapshot = self.snapshot_factory(snapshot_type)
        return self.store.save_snapshot(snapshot)

    def restore_backup(self, snapshot_id: str) -> RuntimeStateSnapshot | None:
        return self.store.load_snapshot(snapshot_id)

    def rotate_backups(self, max_backups: int = 10) -> list[str]:
        snapshots = self.store.list_snapshots()
        if max_backups < 0:
            max_backups = 0
        to_delete = snapshots[: max(0, len(snapshots) - max_backups)]
        deleted: list[str] = []
        for snapshot in to_delete:
            if self.store.delete_snapshot(snapshot.id):
                deleted.append(snapshot.id)
        return deleted

    def create_startup_snapshot(self) -> RuntimeStateSnapshot:
        return self.create_backup("startup")

    def create_shutdown_snapshot(self) -> RuntimeStateSnapshot:
        return self.create_backup("shutdown")

    def create_pre_recovery_snapshot(self) -> RuntimeStateSnapshot:
        return self.create_backup("pre_recovery")

    def recovery_metadata(self) -> dict:
        snapshots = self.store.list_snapshots()
        return {
            "backup_count": len(snapshots),
            "latest_snapshot": snapshots[-1].id if snapshots else None,
            "available_snapshots": [snapshot.id for snapshot in snapshots],
        }
