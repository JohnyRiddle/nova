"""Runtime session primitives."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from nova_core.identity.models import DeviceIdentity, UserIdentity
from nova_core.security.trust_levels import TrustLevel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Session(BaseModel):
    """A local interaction session."""

    session_id: UUID = Field(default_factory=uuid4)
    device_id: UUID
    user_id: UUID
    auth_method: str = "local"
    trust_level: TrustLevel = TrustLevel.TRUSTED
    started_at: datetime = Field(default_factory=utc_now)
    ended_at: datetime | None = None

    @property
    def is_active(self) -> bool:
        return self.ended_at is None

    def end(self) -> None:
        self.ended_at = utc_now()


class SessionManager:
    """Creates and tracks local sessions in memory."""

    def __init__(self) -> None:
        self._sessions: dict[UUID, Session] = {}

    def start_session(
        self,
        device: DeviceIdentity,
        user: UserIdentity | None = None,
        auth_method: str = "local",
        trust_level: TrustLevel | None = None,
    ) -> Session:
        session_user = user or UserIdentity()
        session = Session(
            device_id=device.device_id,
            user_id=session_user.user_id,
            auth_method=auth_method,
            trust_level=trust_level or min(session_user.trust_level, device.trust_level),
        )
        self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: UUID) -> Session | None:
        return self._sessions.get(session_id)

    def end_session(self, session_id: UUID) -> Session:
        session = self._sessions[session_id]
        session.end()
        return session


SessionIdentity = Session
