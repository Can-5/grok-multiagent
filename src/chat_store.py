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

    # ---- Batch 1: ek mesaj özellikleri ----
    def reply_to_message(
        self, session_id: str, index: int, reply_content: str
    ) -> dict[str, Any]:
        """Belirli bir mesaja yanıt ekler (threaded reply)."""
        reply_content = (reply_content or "").strip()
        if not reply_content:
            raise ValueError("Yanıt içeriği boş olamaz.")
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            replies = message.setdefault("replies", [])
            now = _now()
            replies.append(
                {
                    "content": reply_content,
                    "timestamp": now,
                    "role": "assistant",
                }
            )
            session["updated_at"] = now
            self._save_unlocked(document)
        return copy.deepcopy(replies[-1])

    def copy_message(
        self, session_id: str, index: int
    ) -> dict[str, Any]:
        """Bir mesajın kopyasını aynı oturumun sonuna ekler."""
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            messages = session.setdefault("messages", [])
            now = _now()
            copied = dict(message)
            copied["copied_from"] = index
            copied["timestamp"] = now
            copied.pop("edited", None)
            copied.pop("edited_at", None)
            messages.append(copied)
            session["updated_at"] = now
            self._save_unlocked(document)
        return copy.deepcopy(copied)

    def toggle_star(self, session_id: str, index: int) -> bool:
        """Mesajı yıldızlar / yıldızını kaldırır."""
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            message["starred"] = not bool(message.get("starred"))
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return bool(message["starred"])

    def forward_message(
        self, session_id: str, index: int, target_session_id: str
    ) -> dict[str, Any]:
        """Bir mesajı başka bir oturuma iletir."""
        with self._lock:
            document = self._load_unlocked()
            session, message = self._require_message(document, session_id, index)
            target = document["sessions"].get(target_session_id)
            if target is None:
                raise KeyError("target_session")
            messages = target.setdefault("messages", [])
            now = _now()
            forwarded = dict(message)
            forwarded["forwarded_from"] = session_id
            forwarded["forwarded_from_index"] = index
            forwarded["timestamp"] = now
            forwarded.pop("edited", None)
            forwarded.pop("edited_at", None)
            messages.append(forwarded)
            target["updated_at"] = now
            self._save_unlocked(document)
        return copy.deepcopy(forwarded)

    # ---- Batch 2: oturum özellikleri ----
    def clone_session(self, session_id: str, new_title: str | None = None) -> str:
        """Bir oturumu kopyalar ve yeni bir oturum döndürür."""
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
            if session is None:
                raise KeyError("session")
            new_id = uuid.uuid4().hex
            now = _now()
            new_session = copy.deepcopy(session)
            new_session["id"] = new_id
            new_session["title"] = new_title or (session.get("title") or "Yeni sohbet") + " (kopyası)"
            new_session["created_at"] = now
            new_session["updated_at"] = now
            document["sessions"][new_id] = new_session
            self._save_unlocked(document)
        return new_id

    def merge_sessions(self, source_id: str, target_id: str) -> dict[str, Any]:
        """Kaynak oturumun mesajlarını hedef oturuma birleştirir."""
        with self._lock:
            document = self._load_unlocked()
            source = document["sessions"].get(source_id)
            target = document["sessions"].get(target_id)
            if source is None or target is None:
                raise KeyError("session")
            if source_id == target_id:
                raise ValueError("Kaynak ve hedef farklı olmalı.")
            target_messages = target.setdefault("messages", [])
            now = _now()
            for m in source.get("messages", []):
                merged = dict(m)
                merged["merged_from"] = source_id
                merged["timestamp"] = m.get("timestamp") or now
                target_messages.append(merged)
            target["updated_at"] = now
            del document["sessions"][source_id]
            self._save_unlocked(document)
        return {
            "merged_into": target_id,
            "from": source_id,
            "message_count": len(target_messages),
        }

    def set_session_tags(self, session_id: str, tags: list[str]) -> list[str]:
        """Oturum etiketlerini ayarlar."""
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
            if session is None:
                raise KeyError("session")
            clean = [t.strip() for t in tags if t and t.strip()]
            session["tags"] = clean[:20]
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return list(session["tags"])

    def set_session_color(self, session_id: str, color: str) -> str:
        """Oturum rengini ayarlar (hex veya renk adı)."""
        import re

        if not re.match(r"^(#?[0-9a-fA-F]{3,8}|[a-zA-Z]+)$", color or ""):
            raise ValueError("Geçersiz renk.")
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
            if session is None:
                raise KeyError("session")
            session["color"] = color
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return session["color"]

    def set_session_folder(self, session_id: str, folder: str) -> str:
        """Oturumu bir klasöre taşır."""
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
            if session is None:
                raise KeyError("session")
            session["folder"] = (folder or "").strip() or None
            session["updated_at"] = _now()
            self._save_unlocked(document)
        return session.get("folder") or "Genel"

    def bulk_export_sessions(self) -> dict[str, Any]:
        """Tüm oturumları tek bir JSON dökümanı olarak dışa aktarır."""
        with self._lock:
            document = self._load_unlocked()
        return {
            "exported_at": _now(),
            "session_count": len(document.get("sessions", {})),
            "sessions": document.get("sessions", {}),
        }

    def import_sessions(self, data: dict[str, Any]) -> int:
        """Dışa aktarılmış oturumları içe aktarır (var olanları geçer)."""
        imported = 0
        with self._lock:
            document = self._load_unlocked()
            sessions = data.get("sessions", {})
            for sid, s in sessions.items():
                if sid not in document["sessions"]:
                    document["sessions"][sid] = s
                    imported += 1
            self._save_unlocked(document)
        return imported

    def session_stats(self, session_id: str) -> dict[str, Any]:
        """Oturum istatistikleri döndürür."""
        with self._lock:
            document = self._load_unlocked()
            session = document["sessions"].get(session_id)
        if session is None:
            raise KeyError("session")
        messages = session.get("messages", [])
        user_count = sum(1 for m in messages if m.get("role") == "user")
        agent_count = sum(1 for m in messages if m.get("role") == "assistant")
        pinned = sum(1 for m in messages if m.get("pinned"))
        starred = sum(1 for m in messages if m.get("starred"))
        created = session.get("created_at")
        updated = session.get("updated_at")
        duration_sec = None
        if created and updated:
            try:
                from datetime import datetime

                c = datetime.fromisoformat(created)
                u = datetime.fromisoformat(updated)
                duration_sec = (u - c).total_seconds()
            except Exception:
                pass
        return {
            "session_id": session_id,
            "title": session.get("title"),
            "message_count": len(messages),
            "user_messages": user_count,
            "agent_messages": agent_count,
            "pinned": pinned,
            "starred": starred,
            "tags": session.get("tags", []),
            "color": session.get("color"),
            "folder": session.get("folder"),
            "created_at": created,
            "updated_at": updated,
            "duration_sec": duration_sec,
        }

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
