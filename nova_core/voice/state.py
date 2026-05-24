"""Voice state with audit and event integration."""

from __future__ import annotations

import asyncio

from nova_core.audit import AuditDecision, AuditLogger, AuditRecord
from nova_core.events import BaseEvent, EventBus, EventType
from nova_core.identity import SessionIdentity
from nova_core.security import RiskLevel


class VoiceState:
    def __init__(
        self,
        *,
        enabled: bool = False,
        wake_word_enabled: bool = False,
        input_mode: str = "manual",
        output_enabled: bool = True,
        event_bus: EventBus | None = None,
        audit_logger: AuditLogger | None = None,
        session: SessionIdentity | None = None,
    ) -> None:
        self.enabled = enabled
        self.wake_word_enabled = wake_word_enabled
        self.input_mode = input_mode
        self.output_enabled = output_enabled
        self.event_bus = event_bus
        self.audit_logger = audit_logger
        self.session = session

    def enable(self) -> None:
        self.enabled = True
        self._record_state_change("voice_enabled", EventType.VOICE_ENABLED)

    def disable(self) -> None:
        self.enabled = False
        self._record_state_change("voice_disabled", EventType.VOICE_DISABLED)

    def toggle(self) -> bool:
        if self.enabled:
            self.disable()
        else:
            self.enable()
        return self.enabled

    def enable_output(self) -> None:
        self.output_enabled = True
        self._record_state_change("voice_output_enabled", "VOICE_OUTPUT_ENABLED")

    def disable_output(self) -> None:
        self.output_enabled = False
        self._record_state_change("voice_output_disabled", "VOICE_OUTPUT_DISABLED")

    def _record_state_change(self, action: str, event_type: EventType | str) -> None:
        details = {
            "enabled": self.enabled,
            "wake_word_enabled": self.wake_word_enabled,
            "input_mode": self.input_mode,
            "output_enabled": self.output_enabled,
        }
        if self.audit_logger is not None:
            self.audit_logger.log(
                AuditRecord(
                    session_id=self.session.session_id if self.session else None,
                    actor_id=str(self.session.user_id) if self.session else "system",
                    device_id=self.session.device_id if self.session else None,
                    action=action,
                    risk_level=RiskLevel.LOW,
                    decision=AuditDecision.EXECUTED,
                    details=details,
                )
            )
        if self.event_bus is not None:
            asyncio.run(
                self.event_bus.publish(
                    BaseEvent(source="voice_state", event_type=event_type, payload=details)
                )
            )
