from nova_core.state import BackupManager, RecoveryManager, StateIntegrityChecker, StateService, StateStore


def make_service(tmp_path) -> StateService:
    checker = StateIntegrityChecker(tmp_path / "state" / "snapshots")
    store = StateStore(tmp_path / "state", integrity_checker=checker)
    service = StateService(
        store=store,
        backup_manager=BackupManager(store),
        recovery_manager=RecoveryManager(store, memory_path=tmp_path / "memory.json"),
        integrity_checker=checker,
        runtime_context={"runtime_version": "test", "memory_summary": {"count": 0}},
    )
    service.backup_manager.snapshot_factory = service._build_snapshot
    return service


def test_state_service_health_check_works(tmp_path) -> None:
    service = make_service(tmp_path)
    service.create_snapshot()

    health = service.health_check()

    assert health["enabled"] is True
    assert health["healthy"] is True
    assert health["backup_count"] == 1


def test_state_service_restore_and_recover_work(tmp_path) -> None:
    service = make_service(tmp_path)
    snapshot = service.create_snapshot()

    assert service.restore(snapshot.id).id == snapshot.id
    assert service.recover().id is not None


def test_state_service_cleanup_old_backups(tmp_path) -> None:
    service = make_service(tmp_path)
    service.max_backups = 1
    service.create_snapshot("manual")
    service.create_snapshot("automatic")

    deleted = service.cleanup_old_backups()

    assert len(deleted) == 1
