"""Chat history service."""

from __future__ import annotations

from pathlib import Path

from nova_core.chat.errors import ChatSessionValidationError
from nova_core.chat.models import ChatMessage, ChatSession
from nova_core.chat.storage import FileChatSessionStorage
from nova_core.config import AppSettings


class ChatHistoryService:
    def __init__(self, storage: FileChatSessionStorage, settings: AppSettings) -> None:
        self.storage = storage
        self.settings = settings

    @classmethod
    def from_settings(cls, settings: AppSettings) -> "ChatHistoryService":
        sessions_dir = Path(settings.chat_history.sessions_dir)
        if not sessions_dir.is_absolute():
            sessions_dir = Path(settings.nova_home) / sessions_dir
        return cls(
            FileChatSessionStorage(
                sessions_dir,
                max_messages_per_session=settings.chat_history.max_messages_per_session,
                max_message_chars=settings.chat_history.max_message_chars,
            ),
            settings,
        )

    @property
    def enabled(self) -> bool:
        return self.settings.chat_history.enabled

    def create_session(self, title: str | None = None, source: str = "web") -> ChatSession:
        self._enforce_session_limit()
        session = ChatSession.create(title=title or "New Chat", metadata={"source": source})
        return self.storage.create(session)

    def get_session(self, session_id: str) -> ChatSession:
        return self.storage.get(session_id)

    def list_sessions(self) -> list[dict]:
        return [session.summary() for session in self.storage.list()]

    def delete_session(self, session_id: str) -> bool:
        return self.storage.delete(session_id)

    def clear_session(self, session_id: str) -> ChatSession:
        return self.storage.clear(session_id)

    def add_user_message(self, session_id: str, content: str, metadata: dict | None = None) -> ChatSession:
        return self._add_message(session_id, "user", content, metadata)

    def add_assistant_message(self, session_id: str, content: str, metadata: dict | None = None) -> ChatSession:
        return self._add_message(session_id, "assistant", content, metadata)

    def get_or_create_session(self, session_id: str | None, source: str = "web") -> ChatSession:
        if session_id:
            return self.get_session(session_id)
        return self.create_session(source=source)

    def status(self) -> dict:
        sessions_dir = self.storage.sessions_dir
        sessions_dir.mkdir(parents=True, exist_ok=True)
        return {
            "enabled": self.enabled,
            "storage": self.settings.chat_history.storage,
            "sessions_dir": str(sessions_dir),
            "sessions_count": self.storage.count(),
        }

    def _add_message(self, session_id: str, role: str, content: str, metadata: dict | None = None) -> ChatSession:
        if not content:
            raise ChatSessionValidationError("Chat message must not be empty")
        if len(content) > self.settings.chat_history.max_message_chars:
            raise ChatSessionValidationError("Chat message is too long")
        session = self.storage.append_message(session_id, ChatMessage.create(role, content, metadata))
        if self.settings.chat_history.auto_title and role == "user" and session.title == "New Chat":
            session.title = self._title_from_message(content)
            self.storage.save(session)
        return session

    def _title_from_message(self, content: str) -> str:
        title = " ".join(content.split()).strip()
        return title[:60] or "New Chat"

    def _enforce_session_limit(self) -> None:
        sessions = self.storage.list()
        if len(sessions) < self.settings.chat_history.max_sessions:
            return
        for session in sessions[self.settings.chat_history.max_sessions - 1 :]:
            self.storage.delete(session.id)
