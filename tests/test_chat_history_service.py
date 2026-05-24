import pytest

from nova_core.chat import ChatHistoryService, FileChatSessionStorage
from nova_core.chat.errors import ChatSessionValidationError
from nova_core.config import AppSettings


def make_service(tmp_path, *, max_messages: int = 500, max_chars: int = 12000) -> ChatHistoryService:
    settings = AppSettings()
    settings.chat_history.max_messages_per_session = max_messages
    settings.chat_history.max_message_chars = max_chars
    return ChatHistoryService(
        FileChatSessionStorage(
            tmp_path / "sessions",
            max_messages_per_session=max_messages,
            max_message_chars=max_chars,
        ),
        settings,
    )


def test_service_create_and_summary(tmp_path) -> None:
    service = make_service(tmp_path)
    session = service.create_session(source="web")

    summaries = service.list_sessions()

    assert summaries[0]["id"] == session.id
    assert summaries[0]["message_count"] == 0


def test_auto_title_from_first_user_message(tmp_path) -> None:
    service = make_service(tmp_path)
    session = service.create_session()

    service.add_user_message(session.id, "Как запустить NOVA\nна сервере?")

    assert service.get_session(session.id).title == "Как запустить NOVA на сервере?"


def test_add_assistant_message(tmp_path) -> None:
    service = make_service(tmp_path)
    session = service.create_session()

    service.add_assistant_message(session.id, "Привет")

    loaded = service.get_session(session.id)
    assert loaded.messages[0].role == "assistant"
    assert loaded.messages[0].content == "Привет"


def test_too_long_message_rejected(tmp_path) -> None:
    service = make_service(tmp_path, max_chars=2)
    session = service.create_session()

    with pytest.raises(ChatSessionValidationError):
        service.add_user_message(session.id, "long")


def test_clear_and_delete_session(tmp_path) -> None:
    service = make_service(tmp_path)
    session = service.create_session()
    service.add_user_message(session.id, "hello")

    service.clear_session(session.id)
    assert service.get_session(session.id).messages == []
    assert service.delete_session(session.id) is True
