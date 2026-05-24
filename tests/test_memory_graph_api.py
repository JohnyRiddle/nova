import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, LLMSettings, MemorySettings, RuntimeApiSettings


def make_client(tmp_path, *, enabled: bool = True, allow_manual_write: bool = True) -> TestClient:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
    )
    settings.memory_graph.enabled = enabled
    settings.memory_graph.allow_manual_write = allow_manual_write
    return TestClient(create_app(settings=settings))


def node_payload(title: str = "NOVA") -> dict:
    return {
        "type": "project",
        "title": title,
        "content": "NOVA is a local AI operating system project.",
        "tags": ["nova", "ai-os"],
        "confidence": 1.0,
        "source": {"type": "manual"},
        "metadata": {},
    }


def test_memory_node_crud_and_stats(tmp_path) -> None:
    client = make_client(tmp_path)
    created = client.post("/memory/nodes", json=node_payload()).json()
    node_id = created["id"]

    assert client.get(f"/memory/nodes/{node_id}").json()["title"] == "NOVA"
    assert client.get("/memory/nodes?q=local").json()["nodes"][0]["id"] == node_id
    assert client.get("/memory/nodes?type=project").json()["nodes"][0]["id"] == node_id
    assert client.get("/memory/nodes?tag=nova").json()["nodes"][0]["id"] == node_id
    assert client.patch(f"/memory/nodes/{node_id}", json={"title": "NOVA Project"}).json()["title"] == "NOVA Project"
    assert client.get("/memory/graph/stats").json()["nodes_count"] == 1
    assert client.delete(f"/memory/nodes/{node_id}").json()["deleted"] is True


def test_memory_edges_and_export(tmp_path) -> None:
    client = make_client(tmp_path)
    source = client.post("/memory/nodes", json=node_payload("NOVA")).json()
    target = client.post("/memory/nodes", json={**node_payload("Server"), "type": "device"}).json()
    edge = client.post(
        "/memory/edges",
        json={"source_node_id": source["id"], "target_node_id": target["id"], "relation": "uses"},
    ).json()

    assert client.get(f"/memory/nodes/{source['id']}/edges").json()["edges"][0]["id"] == edge["id"]
    exported = client.get("/memory/graph/export").json()
    assert len(exported["nodes"]) == 2
    assert len(exported["edges"]) == 1
    assert client.delete(f"/memory/edges/{edge['id']}").json()["deleted"] is True


def test_memory_graph_rejects_invalid_inputs(tmp_path) -> None:
    client = make_client(tmp_path)
    response = client.post("/memory/nodes", json={**node_payload(), "type": "unknown"})
    assert response.status_code == 400

    response = client.get("/memory/nodes/../bad")
    assert response.status_code in {400, 404}


def test_memory_graph_disabled_and_manual_write_disabled(tmp_path) -> None:
    assert make_client(tmp_path, enabled=False).get("/memory/graph/stats").status_code == 403
    assert make_client(tmp_path, allow_manual_write=False).post("/memory/nodes", json=node_payload()).status_code == 403
