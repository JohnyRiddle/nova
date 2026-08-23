import jsonlines
import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import (
    AppSettings,
    AuditSettings,
    ControlPanelSettings,
    DesktopSettings,
    IdentitySettings,
    LLMSettings,
    MemorySettings,
    RuntimeApiSettings,
)
from nova_core.security import RiskLevel


def make_settings(tmp_path, *, control_enabled: bool = True) -> AppSettings:
    return AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", port=8000, api_prefix=""),
        desktop=DesktopSettings(runtime_mode="server", fallback_to_in_process=True),
        control_panel=ControlPanelSettings(enabled=control_enabled, audit_recent_limit=10),
    )


def make_client(tmp_path, *, control_enabled: bool = True) -> TestClient:
    return TestClient(create_app(settings=make_settings(tmp_path, control_enabled=control_enabled)))


def test_control_overview(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/overview")

    assert response.status_code == 200
    payload = response.json()
    assert payload["runtime"]["status"] == "running"
    assert payload["desktop"]["runtime_mode"] == "server"
    assert payload["desktop"]["server_base_url"] == "http://127.0.0.1:8000"
    assert payload["security"]["permission_engine"] == "enabled"
    assert payload["storage"]["nova_home_available"] is True
    assert payload["chat_history"]["enabled"] is True
    assert payload["chat_history"]["storage"] == "file"


def test_control_capabilities(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/capabilities")

    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "llm.local.generate" in names
    assert "tool.read_file" in names


def test_control_tools(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/tools")

    assert response.status_code == 200
    tools = response.json()
    names = {item["name"] for item in tools}
    assert {"list_directory", "read_file", "write_file", "open_url", "open_app", "run_command"} <= names


def test_control_audit_recent(tmp_path) -> None:
    settings = make_settings(tmp_path)
    logger = AuditLogger(settings.audit.log_path)
    logger.log(
        AuditRecord(
            actor_id="desktop",
            action="permission_check",
            risk_level=RiskLevel.LOW,
            decision=AuditDecision.ALLOW,
            details={"capability": "llm.local.generate", "source": "desktop"},
        )
    )
    client = TestClient(create_app(settings=settings))

    response = client.get("/control/audit/recent?limit=50")

    assert response.status_code == 200
    events = response.json()
    permission_events = [event for event in events if event["event_type"] == "permission_check"]
    assert permission_events
    assert permission_events[-1]["capability"] == "llm.local.generate"
    assert permission_events[-1]["decision"] == "ALLOW"
    assert "metadata" in permission_events[-1]


def test_control_audit_recent_missing_file_is_empty(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control/audit/recent?limit=50")

    assert response.status_code == 200
    assert all(event["event_type"] != "permission_check" for event in response.json())


def test_control_audit_recent_clamps_limit(tmp_path) -> None:
    settings = make_settings(tmp_path)
    logger = AuditLogger(settings.audit.log_path)
    for index in range(220):
        logger.log(
            AuditRecord(
                actor_id="desktop",
                action=f"event_{index}",
                risk_level=RiskLevel.LOW,
                decision=AuditDecision.CREATED,
                details={"source": "desktop"},
            )
        )
    client = TestClient(create_app(settings=settings))

    response = client.get("/control/audit/recent?limit=500")

    assert response.status_code == 200
    assert len(response.json()) == 200


def test_control_page_served(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/control")

    assert response.status_code == 200
    assert "NOVA Runtime Control Panel" in response.text
