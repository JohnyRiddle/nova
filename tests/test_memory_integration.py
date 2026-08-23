import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings
from nova_core.llm.router import ModelRouter


def test_memory_config_appears_in_runtime_status(tmp_path, monkeypatch) -> None:
    async def fake_health(self):
        return {"available": True, "cpu_mode": True}

    monkeypatch.setattr("apps.local_server.services.runtime_service.OllamaProvider.health_check", fake_health)
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(
            storage_path=tmp_path / "memory.json",
            storage_backend="json",
            local_only_by_default=True,
            allow_cloud_memory_context=False,
        ),
        llm=LLMSettings(provider="dummy"),
    )
    client = TestClient(create_app(runtime=build_server_runtime(settings)))

    response = client.get("/runtime/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["memory_enabled"] is True
    assert payload["memory_backend"] == "json"
    assert payload["memory_local_only_by_default"] is True
    assert payload["memory_cloud_context_allowed"] is False


def test_model_router_keeps_sensitive_memory_local() -> None:
    decision = ModelRouter().route(task_type="memory", privacy_level="sensitive")

    assert decision.provider == "local_only"
    assert decision.local_only is True
