from nova_core.state import RuntimeStateSnapshot, StateIntegrityChecker, StateStore


def make_snapshot(snapshot_id: str = "snapshot_001") -> RuntimeStateSnapshot:
    snapshot = RuntimeStateSnapshot(
        id=snapshot_id,
        created_at=f"2026-05-25T00:00:{snapshot_id[-1]}+00:00",
        runtime_version="test",
        snapshot_type="manual",
    )
    snapshot.integrity_hash = StateIntegrityChecker().compute_hash(snapshot)
    return snapshot


def test_state_store_can_save_load_snapshots(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    snapshot = store.save_snapshot(make_snapshot())

    loaded = store.load_snapshot(snapshot.id)

    assert loaded.id == snapshot.id
    assert store.get_latest_snapshot().id == snapshot.id


def test_state_store_survives_missing_directory(tmp_path) -> None:
    store = StateStore(tmp_path / "missing" / "state")

    assert store.list_snapshots() == []
    assert store.snapshots_dir.exists()


def test_state_store_survives_corrupt_json(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    (store.snapshots_dir / "snapshot_bad.json").write_text("{not-json", encoding="utf-8")

    assert store.load_snapshot("snapshot_bad") is None
    assert store.list_snapshots() == []


def test_atomic_writes_work_correctly(tmp_path) -> None:
    store = StateStore(tmp_path / "state", atomic_writes=True)
    snapshot = store.save_snapshot(make_snapshot())

    assert (store.snapshots_dir / f"{snapshot.id}.json").exists()
    assert list(store.snapshots_dir.glob("*.tmp")) == []


def test_state_store_can_delete_snapshots(tmp_path) -> None:
    store = StateStore(tmp_path / "state")
    snapshot = store.save_snapshot(make_snapshot())

    assert store.delete_snapshot(snapshot.id) is True
    assert store.load_snapshot(snapshot.id) is None
