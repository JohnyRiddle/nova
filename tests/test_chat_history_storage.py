import json

import pytest

from nova_core.chat import ChatMessage, ChatSession, FileChatSessionStorage
from nova_core.chat.errors import ChatSessionStorageError, ChatSessionValidationError


def test_create_list_load_delete_session(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions")
    session = storage.create(ChatSession.create())

    assert storage.get(session.id).id == session.id
    assert storage.list()[0].id == session.id
    assert storage.delete(session.id) is True
    assert storage.list() == []


def test_append_message_and_clamp(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions", max_messages_per_session=2)
    session = storage.create(ChatSession.create())

    storage.append_message(session.id, ChatMessage.create("user", "one"))
    storage.append_message(session.id, ChatMessage.create("assistant", "two"))
    storage.append_message(session.id, ChatMessage.create("user", "three"))

    loaded = storage.get(session.id)
    assert [message.content for message in loaded.messages] == ["two", "three"]


def test_message_length_validation(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions", max_message_chars=3)
    session = storage.create(ChatSession.create())

    with pytest.raises(ChatSessionValidationError):
        storage.append_message(session.id, ChatMessage.create("user", "toolong"))


def test_safe_session_id_validation(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions")

    with pytest.raises(ChatSessionValidationError):
        storage.get("../evil")


def test_corrupted_json_raises_safe_error(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions")
    storage.ensure_dir()
    bad_path = storage.sessions_dir / "session_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.json"
    bad_path.write_text("{not-json", encoding="utf-8")

    with pytest.raises(ChatSessionStorageError):
        storage.get("session_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")


def test_corrupted_json_is_skipped_in_list(tmp_path) -> None:
    storage = FileChatSessionStorage(tmp_path / "sessions")
    good = storage.create(ChatSession.create())
    bad_path = storage.sessions_dir / "session_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.json"
    bad_path.write_text(json.dumps([]), encoding="utf-8")

    assert [session.id for session in storage.list()] == [good.id]
