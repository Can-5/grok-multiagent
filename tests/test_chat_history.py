"""Tests for ChatHistory persistence."""

import os
import tempfile

from chat_history import ChatHistory


def test_save_load_list_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "history.json")
        ch = ChatHistory(history_file=path)
        session = "s1"
        ch.save_session(session, [{"role": "user", "content": "merhaba"}])
        assert session in ch.list_sessions()
        loaded = ch.load_session(session)
        assert loaded == [{"role": "user", "content": "merhaba"}]


def test_append_message():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "history.json")
        ch = ChatHistory(history_file=path)
        ch.save_session("s1", [])
        result = ch.append_message("s1", {"role": "user", "content": "a"})
        result = ch.append_message("s1", {"role": "assistant", "content": "b"})
        assert len(result) == 2


def test_load_missing_session_returns_empty():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "history.json")
        ch = ChatHistory(history_file=path)
        assert ch.load_session("nonexistent") == []
