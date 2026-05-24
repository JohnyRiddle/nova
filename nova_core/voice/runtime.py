"""Backend-first push-to-talk voice runtime loop."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.config import AppSettings
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.security import RiskLevel
from nova_core.voice.errors import VoiceProviderError, VoiceRuntimeDisabledError, VoiceRuntimeError
from nova_core.voice.providers import SpeechToTextProvider, TextToSpeechProvider, VoiceSynthesisResult


VOICE_STATE_IDLE = "idle"
VOICE_STATE_LISTENING = "listening"
VOICE_STATE_TRANSCRIBING = "transcribing"
VOICE_STATE_THINKING = "thinking"
VOICE_STATE_SPEAKING = "speaking"
VOICE_STATE_STOPPED = "stopped"
VOICE_STATE_ERROR = "error"


@dataclass
class VoiceRuntimeStatus:
    enabled: bool
    state: str
    mode: str
    stt_provider: str
    tts_provider: str
    active_session_id: str | None = None
    last_transcript: str | None = None
    last_response: str | None = None
    last_error: str | None = None
    updated_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VoiceTurnResult:
    success: bool
    transcript: str
    response_text: str | None
    session_id: str | None
    state: str
    tts: VoiceSynthesisResult | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        if self.tts is not None:
            payload["tts"] = asdict(self.tts)
            payload["tts"].pop("audio_bytes", None)
        return payload


ChatCallable = Callable[[str, str | None, str], Awaitable[Any]]


class VoiceRuntime:
    """Small state machine around STT -> chat runtime -> TTS."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        stt_provider: SpeechToTextProvider,
        tts_provider: TextToSpeechProvider,
        fallback_tts_provider: TextToSpeechProvider | None = None,
        event_bus: EventBus | None = None,
        audit_logger: AuditLogger | None = None,
        session_id: str | None = None,
        actor_id: str | None = None,
        device_id: str | None = None,
        chat_callable: ChatCallable | None = None,
    ) -> None:
        self.settings = settings
        self.stt_provider = stt_provider
        self.tts_provider = tts_provider
        self.fallback_tts_provider = fallback_tts_provider
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.session_id = session_id
        self.actor_id = actor_id
        self.device_id = device_id
        self.chat_callable = chat_callable
        self._status = VoiceRuntimeStatus(
            enabled=settings.voice_runtime.enabled,
            state=VOICE_STATE_IDLE if settings.voice_runtime.enabled else VOICE_STATE_STOPPED,
            mode=settings.voice_runtime.mode,
            stt_provider=stt_provider.name,
            tts_provider=tts_provider.name,
            updated_at=self._now(),
        )

    def set_chat_callable(self, chat_callable: ChatCallable) -> None:
        self.chat_callable = chat_callable

    def status(self) -> VoiceRuntimeStatus:
        return self._status

    def status_dict(self) -> dict[str, Any]:
        status = self._status.to_dict()
        status["tts_fallback_enabled"] = self.settings.voice_runtime.tts_fallback_enabled
        status["tts_fallback_provider"] = self.settings.voice_runtime.tts_fallback_provider
        status["tts_system_enabled"] = self.settings.tts.system.enabled
        status["tts_system_engine"] = self.settings.tts.system.engine
        status["stt_whisper_cpp_enabled"] = self.settings.stt.whisper_cpp.enabled
        status["stt_whisper_cpp_language"] = self.settings.stt.whisper_cpp.language
        status["stt_whisper_cpp_threads"] = self.settings.stt.whisper_cpp.threads
        return status

    async def start_session(self) -> VoiceRuntimeStatus:
        self._ensure_enabled()
        self._set_state(VOICE_STATE_IDLE, error=None)
        await self._publish("VOICE_RUNTIME_STARTED", {"state": self._status.state})
        self._audit("voice_runtime_started", success=True)
        return self._status

    async def stop_session(self) -> VoiceRuntimeStatus:
        self._set_state(VOICE_STATE_STOPPED)
        await self._publish("VOICE_RUNTIME_STOPPED", {"state": self._status.state})
        self._audit("voice_runtime_stopped", success=True)
        return self._status

    async def push_to_talk(
        self,
        *,
        audio: bytes | None = None,
        text_hint: str | None = None,
        audio_path: str | Path | None = None,
        session_id: str | None = None,
        source: str | None = None,
        speak: bool | None = None,
    ) -> VoiceTurnResult:
        self._ensure_enabled()
        source = source or self.settings.voice_runtime.default_source
        speak_response = self.settings.voice_runtime.speak_responses if speak is None else speak
        self._status.active_session_id = session_id
        self._status.last_error = None
        await self._publish("VOICE_PUSH_TO_TALK_STARTED", self._safe_details(source=source, session_id=session_id))
        self._audit("voice_push_to_talk_started", source=source, success=True)
        try:
            self._set_state(VOICE_STATE_LISTENING)
            self._set_state(VOICE_STATE_TRANSCRIBING)
            transcript = self.stt_provider.transcribe(audio, text_hint=text_hint, audio_path=audio_path).strip()
            if not transcript:
                raise VoiceRuntimeError("Empty transcript.")
            if len(transcript) > self.settings.voice_runtime.max_transcript_chars:
                raise VoiceRuntimeError("Transcript exceeds configured maximum length.")
            self._status.last_transcript = transcript

            self._set_state(VOICE_STATE_THINKING)
            if self.chat_callable is None:
                raise VoiceRuntimeError("Voice runtime chat callable is not configured.")
            chat_response = await self.chat_callable(transcript, session_id, source)
            response_text = self._extract_response_text(chat_response)
            returned_session_id = self._extract_session_id(chat_response) or session_id
            self._status.active_session_id = returned_session_id
            self._status.last_response = response_text

            tts_result = None
            if speak_response and response_text:
                self._set_state(VOICE_STATE_SPEAKING)
                tts_result = self._synthesize_with_fallback(response_text)

            self._set_state(VOICE_STATE_IDLE)
            result = VoiceTurnResult(
                success=True,
                transcript=transcript,
                response_text=response_text,
                session_id=returned_session_id,
                state=self._status.state,
                tts=tts_result,
                metadata={
                    "stt_provider": self.stt_provider.name,
                    "tts_provider": self.tts_provider.name,
                    "source": source,
                    "transcript_length": len(transcript),
                    "audio_input": self._audio_input_kind(audio=audio, audio_path=audio_path, text_hint=text_hint),
                },
            )
            await self._publish("VOICE_PUSH_TO_TALK_COMPLETED", self._safe_details(source=source, session_id=returned_session_id, success=True))
            self._audit("voice_push_to_talk_completed", source=source, transcript_length=len(transcript), success=True)
            return result
        except Exception as exc:
            self._set_state(VOICE_STATE_ERROR, error=exc.__class__.__name__)
            await self._publish(
                "VOICE_PUSH_TO_TALK_FAILED",
                self._safe_details(source=source, session_id=session_id, success=False, error_category=exc.__class__.__name__),
            )
            self._audit("voice_push_to_talk_failed", source=source, success=False, error_category=exc.__class__.__name__, decision=AuditDecision.DENY)
            return VoiceTurnResult(
                success=False,
                transcript="",
                response_text=None,
                session_id=session_id,
                state=self._status.state,
                error="Voice request failed safely.",
                metadata={
                    "stt_provider": self.stt_provider.name,
                    "tts_provider": self.tts_provider.name,
                    "error_category": exc.__class__.__name__,
                },
            )

    def _ensure_enabled(self) -> None:
        if not self.settings.voice_runtime.enabled:
            self._status.enabled = False
            self._set_state(VOICE_STATE_STOPPED, error="disabled")
            raise VoiceRuntimeDisabledError("Voice runtime is disabled.")

    def _set_state(self, state: str, *, error: str | None = None) -> None:
        self._status.state = state
        self._status.last_error = error
        self._status.updated_at = self._now()

    def _extract_response_text(self, response: Any) -> str:
        if isinstance(response, dict):
            value = response.get("response") or response.get("text") or response.get("message") or response.get("content")
        else:
            value = getattr(response, "response", None) or getattr(response, "text", None) or getattr(response, "message", None)
        return str(value or "")

    def _extract_session_id(self, response: Any) -> str | None:
        if isinstance(response, dict):
            value = response.get("session_id")
        else:
            value = getattr(response, "session_id", None)
        return str(value) if value else None

    def _synthesize_with_fallback(self, text: str) -> VoiceSynthesisResult:
        try:
            return self.tts_provider.synthesize(text)
        except Exception as exc:
            if not self.settings.voice_runtime.tts_fallback_enabled or self.fallback_tts_provider is None:
                raise VoiceProviderError("Runtime TTS synthesis failed safely.") from exc
            fallback_result = self.fallback_tts_provider.synthesize(text)
            fallback_result.metadata.update(
                {
                    "fallback_used": True,
                    "fallback_provider": self.fallback_tts_provider.name,
                    "original_provider": self.tts_provider.name,
                    "original_error": str(exc) or exc.__class__.__name__,
                }
            )
            return fallback_result

    async def _publish(self, event_type: EventType | str, payload: dict[str, Any]) -> None:
        if self.event_bus is None:
            return
        await self.event_bus.publish(BaseEvent(source="voice_runtime", event_type=event_type, payload=payload))

    def _audit(
        self,
        action: str,
        *,
        source: str = "voice",
        transcript_length: int | None = None,
        success: bool | None = None,
        error_category: str | None = None,
        decision: AuditDecision = AuditDecision.CREATED,
    ) -> None:
        if self.audit_logger is None:
            return
        details: dict[str, Any] = {
            "source": source,
            "mode": self.settings.voice_runtime.mode,
            "state": self._status.state,
            "stt_provider": self.stt_provider.name,
            "tts_provider": self.tts_provider.name,
        }
        if transcript_length is not None:
            details["transcript_length"] = transcript_length
        if success is not None:
            details["success"] = success
        if error_category is not None:
            details["error_category"] = error_category
        self.audit_logger.log(
            AuditRecord(
                session_id=self.session_id,
                actor_id=self.actor_id,
                device_id=self.device_id,
                action=action,
                risk_level=RiskLevel.MEDIUM,
                decision=decision,
                details=details,
            )
        )

    def _safe_details(
        self,
        *,
        source: str,
        session_id: str | None = None,
        success: bool | None = None,
        error_category: str | None = None,
    ) -> dict[str, Any]:
        details: dict[str, Any] = {
            "source": source,
            "mode": self.settings.voice_runtime.mode,
            "stt_provider": self.stt_provider.name,
            "tts_provider": self.tts_provider.name,
        }
        if session_id:
            details["session_id"] = session_id
        if success is not None:
            details["success"] = success
        if error_category:
            details["error_category"] = error_category
        return details

    def _audio_input_kind(
        self,
        *,
        audio: bytes | None,
        audio_path: str | Path | None,
        text_hint: str | None,
    ) -> str:
        if audio_path is not None:
            return "file"
        if audio is not None:
            return "bytes"
        if text_hint is not None:
            return "text_hint"
        return "none"

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()
