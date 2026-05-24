"""File-backed chat session storage."""

from __future__ import annotations

import json
import re
from pathlib import Path

from nova_core.chat.errors import ChatSessionNotFoundError, ChatSessionStorageError, ChatSessionValidationError
from nova_core.chat.models import ChatMessage, ChatSession, utc_now

SAFE_SESSION_RE = re.compile(r"^session_[a-f0-9]{32}$")


class FileChatSessionStorage:
    def __init__(
        self,
        sessions_dir: Path,
        *,
        max_messages_per_session: int = 500,
        max_message_chars: int = 12000,
    ) -> None:
        self.sessions_dir = Path(sessions_dir)
        self.max_messages_per_session = max_messages_per_session
        self.max_message_chars = max_message_chars

    def ensure_dir(self) -> None:
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def create(self, session: ChatSession) -> ChatSession:
        self._validate_session_id(session.id)
        self.ensure_dir()
        self._write(session)
        return session

    def get(self, session_id: str) -> ChatSession:
        path = self._path_for(session_id)
        if not path.exists():
            raise ChatSessionNotFoundError("Chat session not found")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Session file must contain an object")
            return ChatSession.from_dict(data)
        except ChatSessionNotFoundError:
            raise
        except Exception as exc:
            raise ChatSessionStorageError("Chat session file is corrupted") from exc

    def list(self) -> list[ChatSession]:
        self.ensure_dir()
        sessions: list[ChatSession] = []
        for path in self.sessions_dir.glob("session_*.json"):
            try:
                sessions.append(self.get(path.stem))
            except ChatSessionStorageError:
                continue
        return sorted(sessions, key=lambda session: session.updated_at, reverse=True)

    def delete(self, session_id: str) -> bool:
        path = self._path_for(session_id)
        if not path.exists():
            return False
        path.unlink()
        return True

    def clear(self, session_id: str) -> ChatSession:
        session = self.get(session_id)
        session.messages = []
        session.updated_at = utc_now()
        self._write(session)
        return session

    def append_message(self, session_id: str, message: ChatMessage) -> ChatSession:
        self._validate_message(message)
        session = self.get(session_id)
        session.messages.append(message)
        if len(session.messages) > self.max_messages_per_session:
            session.messages = session.messages[-self.max_messages_per_session :]
        session.updated_at = utc_now()
        self._write(session)
        return session

    def save(self, session: ChatSession) -> ChatSession:
        self._write(session)
        return session

    def count(self) -> int:
        self.ensure_dir()
        return len(list(self.sessions_dir.glob("session_*.json")))

    def _path_for(self, session_id: str) -> Path:
        self._validate_session_id(session_id)
        return self.sessions_dir / f"{session_id}.json"

    def _write(self, session: ChatSession) -> None:
        self._validate_session_id(session.id)
        self.ensure_dir()
        path = self._path_for(session.id)
        temp = path.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps(session.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temp.replace(path)

    def _validate_session_id(self, session_id: str) -> None:
        if not SAFE_SESSION_RE.match(session_id):
            raise ChatSessionValidationError("Unsafe chat session id")

    def _validate_message(self, message: ChatMessage) -> None:
        if len(message.content) > self.max_message_chars:
            raise ChatSessionValidationError("Chat message is too long")
