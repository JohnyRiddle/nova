"""Voice agent wrapper."""

from __future__ import annotations

import hashlib
from pathlib import Path

from nova_core.audit import AuditDecision, AuditRecord
from nova_core.agents.base import BaseAgent
from nova_core.agents.models import AgentContext, AgentResult, AgentTask
from nova_core.events import BaseEvent, EventType
from nova_core.permissions import Capability
from nova_core.permissions.permission_engine import PermissionDecision
from nova_core.security import RiskLevel
from nova_core.voice.audio_files import create_recording_path, safe_delete_recording, validate_recording_duration
from nova_core.voice.errors import VoiceProviderError


class VoiceAgent(BaseAgent):
    name: str = "voice"
    capabilities: set[str] = {
        Capability.VOICE_LISTEN,
        Capability.VOICE_TRANSCRIBE,
        Capability.VOICE_SPEAK,
        Capability.VOICE_RECORD,
    }
    allowed_audio_extensions: set[str] = {".wav", ".mp3", ".m4a", ".flac"}

    async def can_handle(self, task: AgentTask) -> bool:
        return await super().can_handle(task) and task.task_type in {
            "voice.test",
            "voice.stt",
            "voice.say",
            "voice.record",
        }

    async def handle(self, task: AgentTask, context: AgentContext) -> AgentResult:
        if task.task_type == "voice.stt":
            return await self._handle_stt(task, context)
        if task.task_type == "voice.say":
            return await self._handle_say(task, context)
        if task.task_type == "voice.record":
            return await self._handle_record(task, context)

        text = task.metadata.get("text", "").strip()
        response = await context.voice_pipeline.process_input(
            text,
            context.session,
            context={"source": task.source, "task_id": task.task_id},
        )
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=True,
            output_text=response,
            data={"input_length": len(text)},
        )

    async def _handle_stt(self, task: AgentTask, context: AgentContext) -> AgentResult:
        raw_path = task.metadata.get("path", "").strip()
        path = Path(raw_path)
        details = self._path_details(path, context.voice_pipeline.stt_provider.provider_name)
        await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_STT_STARTED, payload=details))
        self._audit(context, "voice_stt_started", AuditDecision.CREATED, RiskLevel.MEDIUM, details)

        try:
            if not context.voice_pipeline.state.enabled:
                raise VoiceProviderError("Voice is disabled.")
            if not path.exists() or not path.is_file():
                raise VoiceProviderError("Audio file was not found.")
            if path.suffix.lower() not in self.allowed_audio_extensions:
                raise VoiceProviderError("Audio file extension is not supported.")
            self._check_permission(context, Capability.VOICE_TRANSCRIBE, "voice.transcribe")
            transcript = await context.voice_pipeline.stt_provider.transcribe(str(path), context={"source": task.source, "task_id": task.task_id})
        except VoiceProviderError as exc:
            failed = {**details, "error_category": exc.__class__.__name__}
            await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_STT_FAILED, payload=failed))
            self._audit(context, "voice_stt_failed", AuditDecision.DENY, RiskLevel.MEDIUM, failed)
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Voice STT failed safely.",
                data=failed,
                error=exc.__class__.__name__,
            )

        completed = {**details, "transcript_length": len(transcript), "success": True}
        await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_STT_COMPLETED, payload=completed))
        self._audit(context, "voice_stt_completed", AuditDecision.EXECUTED, RiskLevel.MEDIUM, completed)
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=True,
            output_text=transcript,
            data={"transcript_length": len(transcript), **details},
        )

    async def _handle_say(self, task: AgentTask, context: AgentContext) -> AgentResult:
        text = task.metadata.get("text", "").strip()
        details = {
            "provider": context.voice_pipeline.tts_provider.provider_name,
            "text_length": len(text),
            "output_mode": "local",
        }
        await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_TTS_STARTED, payload=details))
        self._audit(context, "voice_tts_started", AuditDecision.CREATED, RiskLevel.LOW, details)
        try:
            if not context.voice_pipeline.state.output_enabled:
                raise VoiceProviderError("Voice output is disabled.")
            self._check_permission(context, Capability.VOICE_SPEAK, "voice.speak")
            await context.voice_pipeline.tts_provider.speak(text, context={"source": task.source, "task_id": task.task_id})
        except VoiceProviderError as exc:
            failed = {**details, "error_category": exc.__class__.__name__}
            await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_TTS_FAILED, payload=failed))
            self._audit(context, "voice_tts_failed", AuditDecision.DENY, RiskLevel.LOW, failed)
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Voice TTS failed safely.",
                data=failed,
                error=exc.__class__.__name__,
            )

        completed = {**details, "success": True}
        await context.event_bus.publish(BaseEvent(source="voice_agent", event_type=EventType.VOICE_TTS_COMPLETED, payload=completed))
        self._audit(context, "voice_tts_completed", AuditDecision.EXECUTED, RiskLevel.LOW, completed)
        return AgentResult(
            task_id=task.task_id,
            agent_id=str(self.agent_id),
            success=True,
            output_text="Voice output completed.",
            data=completed,
        )

    async def _handle_record(self, task: AgentTask, context: AgentContext) -> AgentResult:
        settings = context.settings.voice
        try:
            duration = validate_recording_duration(
                task.metadata.get("seconds", ""),
                settings.max_record_seconds,
            )
        except VoiceProviderError as exc:
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Voice recording failed safely.",
                error=exc.__class__.__name__,
            )

        output_path = create_recording_path(settings.recording_dir)
        details = {
            "provider": getattr(context.microphone_recorder, "provider_name", "unknown"),
            "duration_seconds": duration,
            "sample_rate": settings.recording_sample_rate,
            "channels": settings.recording_channels,
            "file_extension": output_path.suffix.lower(),
        }
        await context.event_bus.publish(
            BaseEvent(source="voice_agent", event_type=EventType.VOICE_RECORDING_STARTED, payload=details)
        )
        self._audit(context, "voice_recording_started", AuditDecision.CREATED, RiskLevel.MEDIUM, details)

        recording_path: Path | None = None
        try:
            if not settings.recording_enabled:
                raise VoiceProviderError("Microphone recording is disabled.")
            if context.microphone_recorder is None:
                raise VoiceProviderError("Microphone recorder is not configured.")
            self._check_permission(context, Capability.VOICE_RECORD, "voice.record")
            recording_path = await context.microphone_recorder.record_to_file(
                duration,
                output_path,
                settings.recording_sample_rate,
                settings.recording_channels,
            )
            completed = {
                **details,
                "file_size": recording_path.stat().st_size if recording_path.exists() else 0,
                "success": True,
            }
            await context.event_bus.publish(
                BaseEvent(source="voice_agent", event_type=EventType.VOICE_RECORDING_COMPLETED, payload=completed)
            )
            self._audit(context, "voice_recording_completed", AuditDecision.EXECUTED, RiskLevel.MEDIUM, completed)

            response = await context.voice_pipeline.process_input(
                str(recording_path),
                context.session,
                context={"source": task.source, "task_id": task.task_id, "surface": "voice_record"},
            )

            deleted = False
            if settings.delete_temp_recordings:
                deleted = safe_delete_recording(recording_path)
                deleted_details = {**completed, "deleted": deleted}
                await context.event_bus.publish(
                    BaseEvent(
                        source="voice_agent",
                        event_type=EventType.VOICE_RECORDING_DELETED,
                        payload=deleted_details,
                    )
                )
                self._audit(
                    context,
                    "voice_recording_deleted",
                    AuditDecision.EXECUTED if deleted else AuditDecision.DENY,
                    RiskLevel.LOW,
                    deleted_details,
                )

            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=True,
                output_text=response,
                data={**completed, "deleted": deleted},
            )
        except VoiceProviderError as exc:
            failed = {**details, "error_category": exc.__class__.__name__}
            if recording_path is not None and recording_path.exists():
                failed["file_size"] = recording_path.stat().st_size
            await context.event_bus.publish(
                BaseEvent(source="voice_agent", event_type=EventType.VOICE_RECORDING_FAILED, payload=failed)
            )
            self._audit(context, "voice_recording_failed", AuditDecision.DENY, RiskLevel.MEDIUM, failed)
            return AgentResult(
                task_id=task.task_id,
                agent_id=str(self.agent_id),
                success=False,
                output_text="Voice recording failed safely.",
                data=failed,
                error=exc.__class__.__name__,
            )

    def _check_permission(self, context: AgentContext, capability: Capability, target: str) -> None:
        decision = context.permission_engine.check(
            actor_id=str(context.session.user_id),
            trust_level=context.session.trust_level,
            capability=capability,
            target=target,
            context={"source": "voice_agent"},
            agent_capabilities={capability},
        )
        if decision is not PermissionDecision.ALLOW:
            raise VoiceProviderError(f"Permission denied for {capability}.")

    def _path_details(self, path: Path, provider: str) -> dict:
        path_text = str(path)
        return {
            "provider": provider,
            "input_type": "file",
            "extension": path.suffix.lower(),
            "path_hash": hashlib.sha256(path_text.encode("utf-8")).hexdigest()[:16],
            "path_length": len(path_text),
        }

    def _audit(
        self,
        context: AgentContext,
        action: str,
        decision: AuditDecision,
        risk_level: RiskLevel,
        details: dict,
    ) -> None:
        context.audit_logger.log(
            AuditRecord(
                session_id=context.session.session_id,
                actor_id=str(context.session.user_id),
                device_id=context.session.device_id,
                agent_id=self.agent_id,
                action=action,
                risk_level=risk_level,
                decision=decision,
                details=details,
            )
        )
