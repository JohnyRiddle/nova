from pathlib import Path


WEB_DIR = Path("apps/local_server/static/web")


def test_web_ui_contains_manual_save_to_memory_form() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")

    assert "memory-dialog" in html
    assert "memory-form" in html
    assert "memory-type" in html
    for memory_type in ["fact", "project", "preference", "device", "task", "concept"]:
        assert f'value="{memory_type}"' in html


def test_web_js_saves_selected_message_to_memory_graph() -> None:
    js = (WEB_DIR / "web.js").read_text(encoding="utf-8")

    assert 'fetchJson("/memory/nodes"' in js
    assert 'source: "web"' in js
    assert 'type: "manual"' in js
    assert "session_id: activeSessionId" in js
    assert "message_id: selectedMemoryMessage.id" in js
    assert "message_role: selectedMemoryMessage.role" in js


def test_web_js_only_shows_save_button_for_server_messages() -> None:
    js = (WEB_DIR / "web.js").read_text(encoding="utf-8")

    assert "message.id" in js
    assert "Save to Memory" in js


def test_web_js_renders_used_memory_metadata() -> None:
    js = (WEB_DIR / "web.js").read_text(encoding="utf-8")

    assert "renderMemoryUsage" in js
    assert "Used memory:" in js
    assert "showMemoryNodeDetails" in js
    assert "`/memory/nodes/${encodeURIComponent(nodeId)}`" in js
    assert "message.metadata || {}" in js


def test_web_css_contains_memory_visibility_styles() -> None:
    css = (WEB_DIR / "web.css").read_text(encoding="utf-8")

    assert ".message-memory" in css
    assert ".memory-node-chip" in css
    assert ".memory-node-detail" in css
