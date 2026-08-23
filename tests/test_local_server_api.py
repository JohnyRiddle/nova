import jsonlines
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from apps.local_server.runtime import build_server_runtime
from nova_core.config import AppSettings, AuditSettings, IdentitySettings, MemorySettings


def make_settings(tmp_path) -> AppSettings:
    return AppSettings(
        identity=IdentitySettings(device_id_path=tmp_path / "device.json"),
        audit=AuditSettings(log_path=tmp_path / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / "memory.json"),
    )


def read_jsonl(path):
    with jsonlines.open(path) as reader:
        return list(reader)


def make_client(tmp_path):
    settings = make_settings(tmp_path)
    runtime = build_server_runtime(settings)
    return TestClient(create_app(runtime=runtime)), settings, runtime


def test_app_creates_without_running_uvicorn(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    assert client.app.title == "NOVA Runtime API Node"


def test_health_works(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_cors_preflight_allows_desktop_shell_origin(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:1420",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code in {200, 204}
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:1420"
    assert "GET" in response.headers["access-control-allow-methods"]


def test_cors_does_not_allow_remote_origin(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.options(
        "/health",
        headers={
            "Origin": "http://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.headers.get("access-control-allow-origin") is None


def test_runtime_status_works(tmp_path) -> None:
    client, _, runtime = make_client(tmp_path)

    response = client.get("/runtime/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["runtime_id"] == "nova-laptop-main"
    assert payload["node_type"] == "laptop"
    assert payload["mode"] == "local"
    assert "nova_home" in payload
    assert payload["portable_state_enabled"] is True
    assert payload["remote_enabled"] is False
    assert payload["server_connected"] is False
    assert payload["capabilities"] == ["chat", "voice", "memory", "permissions", "plugins"]


def test_chat_works_with_dummy_runtime(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.post("/chat", json={"message": "hello", "source": "api"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["response"] == "NOVA mock response: hello"
    assert payload["task_id"].startswith("task_")
    assert payload["agent_id"]
    assert payload["error"] is None


def test_chat_runtime_dispatch_integration(tmp_path) -> None:
    client, _, runtime = make_client(tmp_path)

    response = client.post("/chat", json={"message": "/plugin echo hello", "source": "api"})

    assert response.status_code == 200
    assert response.json()["response"] == "Echo: hello"


def test_empty_message_rejected(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.post("/chat", json={"message": "   "})

    assert response.status_code == 422


def test_too_long_message_rejected(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.post("/chat", json={"message": "x" * 12001})

    assert response.status_code == 422


def test_audit_does_not_contain_raw_message(tmp_path) -> None:
    client, settings, _ = make_client(tmp_path)

    client.post("/chat", json={"message": "secret api message", "source": "api"})

    records = read_jsonl(settings.audit.log_path)
    serialized = str(records)
    assert "secret api message" not in serialized
    assert any(record["action"] == "api_request_received" for record in records)
    assert any(record["action"] == "api_request_completed" for record in records)
    assert any(record["details"].get("runtime_id") == "nova-laptop-main" for record in records)


def test_legacy_api_prefix_still_available(tmp_path) -> None:
    client, _, _ = make_client(tmp_path)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
