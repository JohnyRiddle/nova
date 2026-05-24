import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings, RuntimeApiSettings


def make_client(tmp_path) -> TestClient:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    return TestClient(create_app(settings=settings))


def test_control_overview_includes_memory_graph(tmp_path) -> None:
    client = make_client(tmp_path)
    client.post(
        "/memory/nodes",
        json={"type": "project", "title": "NOVA", "content": "AI OS", "tags": ["nova"]},
    )

    payload = client.get("/control/overview").json()

    assert payload["memory_graph"]["enabled"] is True
    assert payload["memory_graph"]["nodes_count"] == 1
    assert payload["memory_graph"]["storage"] == "file"


def test_control_health_includes_memory_graph_checks(tmp_path) -> None:
    payload = make_client(tmp_path).get("/control/health/full").json()

    assert payload["checks"]["memory_graph_enabled"]["ok"] is True
    assert payload["checks"]["memory_graph_dir_available"]["ok"] is True
    assert payload["checks"]["memory_graph_dir_writable"]["ok"] is True
    assert payload["checks"]["memory_graph_nodes_readable"]["ok"] is True
    assert payload["checks"]["memory_graph_edges_readable"]["ok"] is True
