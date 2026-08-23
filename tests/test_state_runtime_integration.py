import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings


def make_client(tmp_path, monkeypatch):
    async def fake_health(self):
        return {"available": True, "cpu_mode": True}

    monkeypatch.setattr("apps.local_server.services.runtime_service.OllamaProvider.health_check", fake_health)
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
        llm=LLMSettings(provider="dummy"),
    )
    runtime = build_server_runtime(settings)
    return TestClient(create_app(runtime=runtime)), runtime


def test_runtime_status_exposes_state_fields(tmp_path, monkeypatch) -> None:
    client, _ = make_client(tmp_path, monkeypatch)

    response = client.get("/runtime/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["state_enabled"] is True
    assert payload["latest_snapshot"] is not None
    assert payload["backup_count"] >= 1
    assert payload["recovery_available"] is True
    assert payload["integrity_status"]["valid"] is True


def test_startup_and_shutdown_snapshot_work(tmp_path, monkeypatch) -> None:
    _, runtime = make_client(tmp_path, monkeypatch)
    startup_count = len(runtime.state_service.store.list_snapshots())

    runtime.create_shutdown_snapshot()

    snapshots = runtime.state_service.store.list_snapshots()
    assert startup_count >= 1
    assert snapshots[-1].snapshot_type == "shutdown"
