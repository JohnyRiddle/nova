"""Manual voice pipeline for Phase 4."""

from __future__ import annotations

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.llm import LLMService
from nova_core.permissions import Capability, PermissionDecision, PermissionEngine
from nova_core.security import RiskLevel
from nova_core.voice.errors import VoicePipelineError, VoiceProviderError
from nova_core.voice.state import VoiceState
from nova_core.voice.stt import STTProvider
from nova_core.voice.tts import TTSProvider


SAFE_VOICE_ERROR_MESSAGE = "NOVA не смогла обработать голосовой ввод. Проверьте настройки voice pipeline."


class VoicePipeline:
    def __init__(
        self,
        *,
        state: VoiceState,
        stt_provider: STTProvider,
        tts_provider: TTSProvider,
        llm_service: LLMService,
        permission_engine: PermissionEngine,
        audit_logger: AuditLogger,
        event_bus: EventBus,
    ) -> None:
        self.state = state
        self.stt_provider = stt_provider
        self.tts_provider = tts_provider
        self.llm_service = llm_service
        self.permission_engine = permission_engine
        self.audit_logger = audit_logger
        self.event_bus = event_bus

    async def process_input(
        self,
        audio_input: bytes | str | None,
        session: SessionIdentity,
        context: dict | None = None,
    ) -> str:
        context = context or {}
        input_length = self._input_length(audio_input)
        base_details = {
            "stt_provider": self.stt_provider.provider_name,
            "tts_provider": self.tts_provider.provider_name,
            "input_length": input_length,
            "input_mode": self.state.input_mode,
        }

        await self._publish(EventType.VOICE_PIPELINE_STARTED, base_details)
        self._audit(session, "voice_pipeline_started", AuditDecision.CREATED, RiskLevel.LOW, base_details)

        try:
            self._ensure_enabled()
            self._check_permission(session, Capability.VOICE_LISTEN, "voice.listen")
            await self._publish(EventType.VOICE_INPUT_RECEIVED, {"input_length": input_length})

            self._check_permission(session, Capability.VOICE_TRANSCRIBE, "voice.transcribe")
            await self._publish(EventType.VOICE_TRANSCRIPTION_STARTED, base_details)
            self._audit(
                session,
                "voice_transcription_started",
                AuditDecision.CREATED,
                RiskLevel.MEDIUM,
                base_details,
            )
            transcript = await self.stt_provider.transcribe(audio_input, context=context)
            transcript_details = {
                **base_details,
                "transcript_length": len(transcript),
            }
            await self._publish(EventType.VOICE_TRANSCRIPTION_COMPLETED, transcript_details)
            self._audit(
                session,
                "voice_transcription_completed",
                AuditDecision.EXECUTED,
                RiskLevel.MEDIUM,
                transcript_details,
            )

            response = await self.llm_service.generate_response(
                transcript,
                session,
                context={**context, "surface": "voice"},
            )

            if self.state.output_enabled:
                self._check_permission(session, Capability.VOICE_SPEAK, "voice.speak")
                tts_details = {**base_details, "response_length": len(response)}
                await self._publish(EventType.VOICE_TTS_STARTED, tts_details)
                self._audit(session, "voice_tts_started", AuditDecision.CREATED, RiskLevel.LOW, tts_details)
                await self.tts_provider.speak(response, context=context)
                await self._publish(EventType.VOICE_TTS_COMPLETED, tts_details)
                self._audit(session, "voice_tts_completed", AuditDecision.EXECUTED, RiskLevel.LOW, tts_details)

            complete_details = {**base_details, "response_length": len(response)}
            await self._publish(EventType.VOICE_PIPELINE_COMPLETED, complete_details)
            self._audit(
                session,
                "voice_pipeline_completed",
                AuditDecision.EXECUTED,
                RiskLevel.LOW,
                complete_details,
            )
            return response
        except (VoicePipelineError, VoiceProviderError) as exc:
            failure_details = {**base_details, "error": str(exc)}
            await self._publish(EventType.VOICE_PIPELINE_FAILED, failure_details)
            self._audit(
                session,
                "voice_pipeline_failed",
                AuditDecision.DENY,
                RiskLevel.MEDIUM,
                failure_details,
            )
            return SAFE_VOICE_ERROR_MESSAGE

    def _ensure_enabled(self) -> None:
        if not self.state.enabled:
            raise VoicePipelineError("Voice is disabled.")

    def _check_permission(
        self,
        session: SessionIdentity,
        capability: Capability,
        target: str,
    ) -> None:
        decision = self.permission_engine.check(
            actor_id=str(session.user_id),
            trust_level=session.trust_level,
            capability=capability,
            target=target,
            context={"source": "voice_pipeline"},
            agent_capabilities={capability},
        )
        if decision is not PermissionDecision.ALLOW:
            raise VoicePipelineError(f"Permission denied for {capability}.")

    async def _publish(self, event_type: EventType | str, payload: dict) -> None:
        await self.event_bus.publish(BaseEvent(source="voice_pipeline", event_type=event_type, payload=payload))

    def _audit(
        self,
        session: SessionIdentity,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        self.audit_logger.log(
            AuditRecord(
                session_id=session.session_id,
                actor_id=str(session.user_id),
                device_id=session.device_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )

    def _input_length(self, audio_input: bytes | str | None) -> int:
        if audio_input is None:
            return 0
        return len(audio_input)
