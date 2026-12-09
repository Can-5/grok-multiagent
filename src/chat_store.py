"""Persistent, thread-safe chat history with session search and export."""

from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _title(content: str, limit: int = 60) -> str:
    single_line = " ".join(content.strip().split())
    if len(single_line) <= limit:
        return single_line or "Yeni sohbet"
    return single_line[: limit - 1].rstrip() + "…"


class ChatStore:
    """Small JSON document store; all mutations are atomic and serialized."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        if path is None:
            project_root = Path(__file__).resolve().parents[1]
            configured = os.environ.get("GROK_CHAT_HISTORY_PATH")
            path = configured or project_root / "data" / "chat_history.json"
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"sessions": {}}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A damaged/unreadable history must not make the application unusable.
            return {"sessions": {}}
        if not isinstance(raw, dict) or not isinstance(raw.get("sessions"), dict):
            return {"sessions": {}}
        return raw

    def _save_unlocked(self, document: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(f".{self.path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(
                json.dumps(document, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.path)
        finally:
            if temporary.exists():
                temporary.unlink()

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            summaries = []
            for session_id, session in document["sessions"].items():
                messages = session.get("messages", [])
                summaries.append(
                    {
                        "id": session_id,
                        "title": session.get("title") or "Yeni sohbet",
                        "agent_name": session.get("agent_name") or "supervisor",
                        "created_at": session.get("created_at") or "",
                        "updated_at": session.get("updated_at") or "",
                        "message_count": len(messages),
                    }
                )
            return sorted(
                summaries,
                key=lambda item: item["updated_at"],
                reverse=True,
            )

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._lock:
            session = self._load_unlocked()["sessions"].get(session_id)
            return copy.deepcopy(session) if session is not None else None

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        session = self.get_session(session_id)
        if session is None:
            return []
        return copy.deepcopy(session.get("messages", []))

    def append_exchange(
        self,
        session_id: str,
        user_content: str,
        assistant_content: str,
        agent_name: str,
    ) -> dict[str, Any]:
        """Append a user/assistant pair without exposing partially written JSON."""
        with self._lock:
            document = self._load_unlocked()
            sessions = document.setdefault("sessions", {})
            now = _now()
            if session_id not in sessions:
                sessions[session_id] = {
                    "id": session_id,
                    "title": _title(user_content),
                    "agent_name": agent_name,
                    "created_at": now,
                    "updated_at": now,
                    "messages": [],
                }
            session = sessions[session_id]
            messages = session.setdefault("messages", [])
            messages.append(
                {
                    "role": "user",
                    "content": user_content,
                    "timestamp": now,
                }
            )
            messages.append(
                {
                    "role": "assistant",
                    "content": assistant_content,
                    "agent": agent_name,
                    "timestamp": _now(),
                }
            )
            session["updated_at"] = messages[-1]["timestamp"]
            session["agent_name"] = agent_name
            if len(messages) == 2 and session.get("title") in (None, "", "Yeni sohbet"):
                session["title"] = _title(user_content)
            self._save_unlocked(document)
            return copy.deepcopy(session)

    def rename_session(self, session_id: str, title: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
            if session is None:
                return False
            session["title"] = title
            self._save_unlocked(document)
            return True

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            if session_id not in document["sessions"]:
                return False
            del document["sessions"][session_id]
            self._save_unlocked(document)
            return True

    # ---- per-message mutations ----
    def _require_message(self, document: dict[str, Any], session_id: str, index: int):
        session = document["sessions"].get(session_id)
        if session is None:
            raise KeyError("session")
        messages = session.get("messages", [])
        if index < 0 or index >= len(messages):
            raise KeyError("message")
        return session, messages[index]

    def edit_message(self, session_id: str, index: int, new_content: str) -> dict[str, Any]:
        new_content = (new_content or "").strip()
        if not new_content:
            raise ValueError("İçerik boş olamaz.")
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            if message.get("role") != "user":
                raise ValueError("Yalnızca kullanıcı mesajı düzenlenebilir.")
            message["content"] = new_content
            message["edited"] = True
            message["edited_at"] = _now()
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return copy.deepcopy(message)

    def delete_message(self, session_id: str, index: int) -> dict[str, Any]:
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            messages = session.setdefault("messages", [])
            removed = messages.pop(index)
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return copy.deepcopy(removed)

    def toggle_reaction(self, session_id: str, index: int, reaction: str) -> list[str]:
        reaction = (reaction or "").strip()
        if not reaction:
            raise ValueError("Tepki boş olamaz.")
        if len(reaction) > 32:
            raise ValueError("Tepki en fazla 32 karakter.")
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            reactions = message.setdefault("reactions", [])
            if reaction in reactions:
                reactions.remove(reaction)
            else:
                reactions.append(reaction)
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return list(message["reactions"])

    def toggle_pin(self, session_id: str, index: int) -> bool:
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            message["pinned"] = not bool(message.get("pinned"))
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return bool(message["pinned"])

    def search(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        needle = query.strip().casefold()
        if not needle:
            return []
        results: list[dict[str, Any]] = []
        with self._lock:
            document = self._load_unlocked()
            for session_id, session in document["sessions"].items():
                session_title = session.get("title") or "Yeni sohbet"
                for message_index, message in enumerate(session.get("messages", [])):
                    content = str(message.get("content", ""))
                    match_at = content.casefold().find(needle)
                    if match_at < 0:
                        continue
                    start = max(0, match_at - 50)
                    end = min(len(content), match_at + len(needle) + 80)
                    snippet = content[start:end]
                    if start:
                        snippet = "…" + snippet
                    if end < len(content):
                        snippet += "…"
                    results.append(
                        {
                            "session_id": session_id,
                            "session_title": session_title,
                            "message_index": message_index,
                            "role": message.get("role", "user"),
                            "timestamp": message.get("timestamp", ""),
                            "snippet": snippet,
                        }
                    )
                    if len(results) >= limit:
                        return results
            return results
