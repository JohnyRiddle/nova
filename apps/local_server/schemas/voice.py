"""Schemas for the Voice Runtime API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class VoiceStatusResponse(BaseModel):
    enabled: bool
    state: str
    mode: str
    stt_provider: str
    tts_provider: str
    tts_fallback_enabled: bool | None = None
    tts_fallback_provider: str | None = None
    tts_system_enabled: bool | None = None
    tts_system_engine: str | None = None
    stt_whisper_cpp_enabled: bool | None = None
    stt_whisper_cpp_language: str | None = None
    stt_whisper_cpp_threads: int | None = None
    active_session_id: str | None = None
    last_transcript: str | None = None
    last_response: str | None = None
    last_error: str | None = None
    updated_at: str | None = None


class VoiceSessionStartResponse(VoiceStatusResponse):
    pass


class VoiceSessionStopResponse(VoiceStatusResponse):
    pass


class VoicePushToTalkRequest(BaseModel):
    text_hint: str | None = None
    audio_path: str | None = None
    session_id: str | None = None
    speak: bool = True


class VoiceSynthesisResponse(BaseModel):
    text: str
    audio_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class VoicePushToTalkResponse(BaseModel):
    success: bool
    transcript: str
    response_text: str | None = None
    session_id: str | None = None
    state: str
    tts: VoiceSynthesisResponse | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
