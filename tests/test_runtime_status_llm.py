import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings, OllamaSettings


def make_ollama_client(tmp_path):
    settings = AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
        llm=LLMSettings(provider="ollama", default_model="qwen2.5:7b-instruct", timeout_seconds=120),
        ollama=OllamaSettings(base_url="http://127.0.0.1:11434"),
    )
    return TestClient(create_app(runtime=build_server_runtime(settings)))


def test_runtime_status_with_available_ollama(tmp_path, monkeypatch) -> None:
    async def fake_health(self):
        return {"available": True, "cpu_mode": True}

    monkeypatch.setattr("apps.local_server.services.runtime_service.OllamaProvider.health_check", fake_health)
    client = make_ollama_client(tmp_path)

    response = client.get("/runtime/status")

    assert response.status_code == 200
    llm = response.json()["llm"]
    assert llm["provider"] == "ollama"
    assert llm["model"] == "qwen2.5:7b-instruct"
    assert llm["available"] is True
    assert llm["cpu_mode"] is True
    assert llm["base_url"] == "http://127.0.0.1:11434"
    payload = response.json()
    assert payload["task_graph_enabled"] is True
    assert payload["deterministic_planning"] is True
    assert payload["parallel_execution"] is False
    assert payload["stop_on_failure"] is True
    assert payload["memory_enabled"] is True
    assert payload["memory_backend"] == "json"
    assert payload["memory_local_only_by_default"] is True
    assert payload["memory_cloud_context_allowed"] is False


def test_runtime_status_with_unavailable_ollama(tmp_path, monkeypatch) -> None:
    async def fake_health(self):
        raise RuntimeError("Ollama is not reachable")

    monkeypatch.setattr("apps.local_server.services.runtime_service.OllamaProvider.health_check", fake_health)
    client = make_ollama_client(tmp_path)

    response = client.get("/runtime/status")

    assert response.status_code == 200
    llm = response.json()["llm"]
    assert llm["available"] is False
    assert llm["error"] == "Ollama is not reachable"
