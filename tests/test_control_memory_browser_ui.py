from pathlib import Path


CONTROL_DIR = Path("apps/local_server/static/control")


def test_control_page_contains_memory_browser_ui() -> None:
    html = (CONTROL_DIR / "index.html").read_text(encoding="utf-8")

    assert "Memory Browser" in html
    assert "memory-search" in html
    assert "memory-type-filter" in html
    assert "memory-tag-filter" in html
    assert "memory-archived-filter" in html
    assert "memory-detail-form" in html
    assert "memory-export-button" in html


def test_control_js_uses_memory_graph_endpoints() -> None:
    js = (CONTROL_DIR / "control.js").read_text(encoding="utf-8")

    assert 'json("/memory/graph/stats")' in js
    assert "`/memory/nodes?${memoryQuery()}`" in js
    assert "`/memory/nodes/${encodeURIComponent(nodeId)}`" in js
    assert 'json("/memory/graph/export")' in js
    assert 'method: "PATCH"' in js
    assert 'method: "DELETE"' in js


def test_control_css_contains_memory_browser_layout() -> None:
    css = (CONTROL_DIR / "control.css").read_text(encoding="utf-8")

    assert ".memory-toolbar" in css
    assert ".memory-layout" in css
    assert ".memory-node-item" in css
    assert ".memory-detail" in css
