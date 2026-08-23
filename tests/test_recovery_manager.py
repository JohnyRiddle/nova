from nova_core.state import RecoveryManager, RuntimeStateSnapshot, StateIntegrityChecker, StateStore


def make_snapshot(snapshot_id: str, second: int) -> RuntimeStateSnapshot:
    snapshot = RuntimeStateSnapshot(
        id=snapshot_id,
        created_at=f"2026-05-25T00:00:{second:02d}+00:00",
        runtime_version="test",
        snapshot_type="manual",
    )
    snapshot.integrity_hash = StateIntegrityChecker().compute_hash(snapshot)
    return snapshot


def test_recovery_manager_skips_corrupt_snapshots(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    good = store.save_snapshot(make_snapshot("snapshot_good", 1))
    (store.snapshots_dir / "snapshot_bad.json").write_text("{not-json", encoding="utf-8")
    recovery = RecoveryManager(store)

    recovered = recovery.recover_latest_valid_state()

    assert recovered.id == good.id


def test_recovery_manager_restores_latest_valid_snapshot(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    store.save_snapshot(make_snapshot("snapshot_001", 1))
    latest = store.save_snapshot(make_snapshot("snapshot_002", 2))

    recovered = RecoveryManager(store).recover_latest_valid_state()

    assert recovered.id == latest.id


def test_recovery_manager_generates_structured_report(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    snapshot = store.save_snapshot(make_snapshot("snapshot_001", 1))
    recovery = RecoveryManager(store)
    recovery.recover_snapshot(snapshot.id)

    report = recovery.generate_recovery_report()

    assert report["recovered"] is True
    assert report["used_snapshot"] == snapshot.id
    assert report["warnings"] == []


def test_recovery_manager_repairs_corrupt_memory(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    memory_path = tmp_path / "memory.json"
    memory_path.write_text("{broken", encoding="utf-8")

    report = RecoveryManager(store, memory_path=memory_path).attempt_memory_repair()

    assert report["repaired_files"] == [str(memory_path)]
    assert memory_path.read_text(encoding="utf-8") == "[]\n"
