"""Sohbet geçmişi kalıcı saklama (JSON dosyası)."""

from __future__ import annotations

import json
import os
import threading
from typing import Any

HISTORY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
HISTORY_FILE = os.path.join(HISTORY_DIR, "chat_history.json")


class ChatHistory:
    def __init__(self, history_file: str = HISTORY_FILE) -> None:
        self.history_file = history_file
        self._lock = threading.RLock()
        os.makedirs(os.path.dirname(self.history_file), exist_ok=True)
        if not os.path.exists(self.history_file):
            self._write({})

    def _read(self) -> dict[str, Any]:
        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _write(self, data: dict[str, Any]) -> None:
        tmp = self.history_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.history_file)

    def list_sessions(self) -> list[str]:
        with self._lock:
            return sorted(self._read().keys())

    def load_session(self, session_id: str) -> list[dict[str, str]]:
        with self._lock:
            data = self._read()
            return data.get(session_id, [])

    def save_session(self, session_id: str, messages: list[dict[str, str]]) -> None:
        with self._lock:
            data = self._read()
            data[session_id] = messages
            self._write(data)

    def append_message(
        self, session_id: str, message: dict[str, str]
    ) -> list[dict[str, str]]:
        with self._lock:
            messages = self.load_session(session_id)
            messages.append(message)
            self.save_session(session_id, messages)
            return messages

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            data = self._read()
            if session_id in data:
                del data[session_id]
                self._write(data)
                return True
            return False
