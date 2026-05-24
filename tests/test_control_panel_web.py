import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import (
    AppSettings,
    AuditSettings,
    ControlPanelSettings,
    IdentitySettings,
    LLMSettings,
    MemorySettings,
    RuntimeApiSettings,
)


def make_client(tmp_path, *, enabled: bool = True) -> TestClient:
    settings = AppSettings(
        nova_home=tmp_path / ".nova",
        data_dir=tmp_path / ".nova",
        identity=IdentitySettings(device_id_path=tmp_path / ".nova" / "device.json"),
        audit=AuditSettings(log_path=tmp_path / ".nova" / "audit" / "audit.jsonl"),
        memory=MemorySettings(storage_path=tmp_path / ".nova" / "memory" / "memory.json"),
        llm=LLMSettings(provider="dummy", default_model="nova-dummy", model="nova-dummy"),
        runtime_api=RuntimeApiSettings(host="127.0.0.1", api_prefix=""),
        control_panel=ControlPanelSettings(enabled=enabled),
    )
    return TestClient(create_app(settings=settings))


def test_control_page_returns_html(tmp_path) -> None:
    response = make_client(tmp_path).get("/control")

    assert response.status_code == 200
    assert "NOVA Runtime Control Panel" in response.text
    assert "/control/control.css" in response.text
    assert "/control/control.js" in response.text


def test_control_static_assets(tmp_path) -> None:
    client = make_client(tmp_path)

    css = client.get("/control/control.css")
    js = client.get("/control/control.js")

    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]


def test_control_page_disabled(tmp_path) -> None:
    client = make_client(tmp_path, enabled=False)

    response = client.get("/control")

    assert response.status_code == 404
