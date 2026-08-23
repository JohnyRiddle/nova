from nova_core.state import RuntimeStateSnapshot, StateIntegrityChecker


def test_runtime_state_snapshot_serialization_works() -> None:
    snapshot = RuntimeStateSnapshot(
        id="snapshot_001",
        created_at="2026-05-25T00:00:00+00:00",
        runtime_version="test",
        memory_summary={"count": 1},
        active_tasks=[{"id": "task"}],
        config_summary={"profile": "local"},
        metadata={"source": "test"},
        snapshot_type="manual",
    )
    snapshot.integrity_hash = StateIntegrityChecker().compute_hash(snapshot)

    payload = snapshot.to_dict()

    assert payload["id"] == "snapshot_001"
    assert payload["memory_summary"] == {"count": 1}
    assert payload["integrity_hash"] == snapshot.integrity_hash
