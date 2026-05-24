import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.local_server.app import create_app
from nova_core.config import (
    AppSettings,
    AuditSettings,
    IdentitySettings,
    LLMSettings,
    MemorySettings,
    RuntimeApiSettings,
)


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


def test_web_static_files_are_served(tmp_path) -> None:
    client = make_client(tmp_path)

    css = client.get("/web/web.css")
    js = client.get("/web/web.js")
    manifest = client.get("/web/manifest.webmanifest")
    icon = client.get("/web/icon.svg")

    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert manifest.status_code == 200
    assert "manifest" in manifest.headers["content-type"]
    assert icon.status_code == 200
    assert "image/svg+xml" in icon.headers["content-type"]


def test_web_html_has_no_inline_script_or_style(tmp_path) -> None:
    html = make_client(tmp_path).get("/web").text.lower()

    assert "<script src=\"/web/web.js\"></script>" in html
    assert "<style" not in html
    assert "onclick=" not in html
    assert "<script>" not in html


def test_web_js_contains_runtime_and_chat_calls(tmp_path) -> None:
    js = make_client(tmp_path).get("/web/web.js").text

    assert 'fetchJson("/runtime/status")' in js
    assert 'fetchJson("/chat"' in js
    assert "localStorage" in js
