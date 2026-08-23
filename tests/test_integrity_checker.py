from pathlib import Path

from nova_core.state import RuntimeStateSnapshot, StateIntegrityChecker


def make_snapshot(snapshot_id: str = "snapshot_001") -> RuntimeStateSnapshot:
    snapshot = RuntimeStateSnapshot(
        id=snapshot_id,
        created_at="2026-05-25T00:00:00+00:00",
        runtime_version="test",
        snapshot_type="manual",
    )
    snapshot.integrity_hash = StateIntegrityChecker().compute_hash(snapshot)
    return snapshot


def test_integrity_hash_generation_is_deterministic() -> None:
    checker = StateIntegrityChecker()
    snapshot = make_snapshot()

    assert checker.compute_hash(snapshot) == checker.compute_hash(snapshot.to_dict())


def test_integrity_checker_validates_snapshot() -> None:
    checker = StateIntegrityChecker()

    report = checker.validate_snapshot(make_snapshot())

    assert report["valid"] is True
    assert report["errors"] == []


def test_integrity_checker_detects_corrupted_json_file(tmp_path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{not-json", encoding="utf-8")

    report = StateIntegrityChecker().validate_json_file(path)

    assert report["valid"] is False
    assert report["checked_files"] == 1


def test_integrity_checker_generates_report(tmp_path) -> None:
    path = tmp_path / "snapshot_001.json"
    path.write_text(make_snapshot().stable_json() + "\n", encoding="utf-8")

    report = StateIntegrityChecker(tmp_path).generate_integrity_report()

    assert report["valid"] is True
    assert report["checked_files"] == 1
