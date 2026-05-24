"""Safe helpers for temporary voice recording files."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from nova_core.voice.errors import VoiceProviderError


def create_recording_path(recording_dir: Path) -> Path:
    recording_dir.mkdir(parents=True, exist_ok=True)
    return recording_dir / f"nova_recording_{uuid4().hex}.wav"


def validate_recording_duration(seconds: int, max_seconds: int) -> int:
    try:
        duration = int(seconds)
    except (TypeError, ValueError) as exc:
        raise VoiceProviderError("Recording duration must be a whole number of seconds.") from exc
    if duration <= 0:
        raise VoiceProviderError("Recording duration must be greater than zero.")
    if duration > max_seconds:
        raise VoiceProviderError("Recording duration exceeds configured maximum.")
    return duration


def safe_delete_recording(path: Path) -> bool:
    try:
        if path.exists() and path.is_file():
            path.unlink()
            return True
    except OSError:
        return False
    return False
