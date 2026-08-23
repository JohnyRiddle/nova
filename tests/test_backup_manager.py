from nova_core.state import BackupManager, RuntimeStateSnapshot, StateStore


def snapshot_factory():
    counter = {"value": 0}

    def build(snapshot_type: str) -> RuntimeStateSnapshot:
        counter["value"] += 1
        return RuntimeStateSnapshot(
            id=f"snapshot_{counter['value']:03d}",
            created_at=f"2026-05-25T00:00:{counter['value']:02d}+00:00",
            runtime_version="test",
            snapshot_type=snapshot_type,
        )

    return build


def test_backup_manager_creates_backups(tmp_path) -> None:
    manager = BackupManager(StateStore(tmp_path / "state"), snapshot_factory())

    snapshot = manager.create_backup()

    assert snapshot.snapshot_type == "manual"
    assert manager.restore_backup(snapshot.id).id == snapshot.id


def test_backup_manager_rotates_backups(tmp_path) -> None:
    manager = BackupManager(StateStore(tmp_path / "state"), snapshot_factory())
    for _ in range(3):
        manager.create_backup()

    deleted = manager.rotate_backups(max_backups=2)

    assert deleted == ["snapshot_001"]
    assert [snapshot.id for snapshot in manager.store.list_snapshots()] == ["snapshot_002", "snapshot_003"]


def test_backup_manager_creates_startup_shutdown_pre_recovery(tmp_path) -> None:
    manager = BackupManager(StateStore(tmp_path / "state"), snapshot_factory())

    assert manager.create_startup_snapshot().snapshot_type == "startup"
    assert manager.create_shutdown_snapshot().snapshot_type == "shutdown"
    assert manager.create_pre_recovery_snapshot().snapshot_type == "pre_recovery"
