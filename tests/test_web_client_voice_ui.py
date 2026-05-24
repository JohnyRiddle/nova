from pathlib import Path


WEB_DIR = Path("apps/local_server/static/web")


def test_web_ui_contains_voice_panel() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")

    assert "Voice runtime MVP" in html
    assert "voice-push-button" in html
    assert "voice-tts-state" in html
    assert "voice-record-start-button" in html
    assert "voice-record-stop-button" in html
    assert "voice-record-cancel-button" in html
    assert "voice-format" in html
    assert "Text voice test" in html
    assert "Start recording" in html
    assert "Stop and send" in html


def test_web_js_references_voice_push_to_talk_endpoint() -> None:
    script = (WEB_DIR / "web.js").read_text(encoding="utf-8")

    assert "/voice/session/status" in script
    assert "/voice/push-to-talk" in script
    assert "text_hint" in script
    assert "navigator.mediaDevices.getUserMedia" in script
    assert "MediaRecorder" in script
    assert "FormData" in script
    assert "file" in script
    assert "fallback used" in script
