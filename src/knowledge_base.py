"""Bilgi Havuzu (Knowledge Base) modülü.

Döküman yükleme, arama, kategorileme, etiketleme ve benzerlik tabanlı
bilgi çıkarma işlemlerini sağlar.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class KnowledgeBase:
    """İş parçacığı güvenli bilgi havuzu yöneticisi."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        if path is None:
            project_root = Path(__file__).resolve().parents[1]
            configured = os.environ.get("GROK_KNOWLEDGE_BASE_PATH")
            path = configured or project_root / "data" / "knowledge_base.json"
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"kb_items": {}, "categories": {}, "tags": {}}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"kb_items": {}, "categories": {}, "tags": {}}
        if not isinstance(raw, dict):
            return {"kb_items": {}, "categories": {}, "tags": {}}
        raw.setdefault("kb_items", {})
        raw.setdefault("categories", {})
        raw.setdefault("tags", {})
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

    # ---- Kategori işlemleri ----
    def create_category(self, name: str, description: str = "") -> str:
        category_id = uuid.uuid4().hex
        with self._lock:
            document = self._load_unlocked()
            document["categories"][category_id] = {
                "id": category_id,
                "name": name.strip(),
                "description": description,
                "created_at": _now(),
                "item_count": 0,
            }
            self._save_unlocked(document)
        return category_id

    def list_categories(self) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return list(document["categories"].values())

    # ---- Etiket işlemleri ----
    def create_tag(self, name: str, color: str = "#8b5cf6") -> str:
        tag_id = uuid.uuid4().hex
        with self._lock:
            document = self._load_unlocked()
            document["tags"][tag_id] = {
                "id": tag_id,
                "name": name.strip(),
                "color": color,
                "created_at": _now(),
                "item_count": 0,
            }
            self._save_unlocked(document)
        return tag_id

    def list_tags(self) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return list(document["tags"].values())

    # ---- KB öğesi işlemleri ----
    def add_item(
        self,
        title: str,
        content: str,
        category_id: str | None = None,
        tag_ids: list[str] | None = None,
        source: str = "manual",
    ) -> dict[str, Any]:
        """Yeni bilgi havuzu öğesi ekler."""
        item_id = uuid.uuid4().hex
        now = _now()
        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
        with self._lock:
            document = self._load_unlocked()
            item = {
                "id": item_id,
                "title": title.strip(),
                "content": content,
                "category_id": category_id,
                "tag_ids": tag_ids or [],
                "source": source,
                "content_hash": content_hash,
                "created_at": now,
                "updated_at": now,
                "view_count": 0,
                "rating": 0,
            }
            document["kb_items"][item_id] = item
            # Kategori ve etiket sayaçlarını güncelle
            if category_id and category_id in document["categories"]:
                document["categories"][category_id]["item_count"] += 1
            for tid in item["tag_ids"]:
                if tid in document["tags"]:
                    document["tags"][tid]["item_count"] += 1
            self._save_unlocked(document)
        return copy.deepcopy(item)

    def list_items(
        self,
        category_id: str | None = None,
        tag_id: str | None = None,
        search: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            items = list(document["kb_items"].values())
            if category_id:
                items = [i for i in items if i.get("category_id") == category_id]
            if tag_id:
                items = [i for i in items if tag_id in i.get("tag_ids", [])]
            if search:
                needle = search.strip().casefold()
                items = [
                    i
                    for i in items
                    if needle in i.get("title", "").casefold()
                    or needle in i.get("content", "").casefold()
                ]
            items.sort(key=lambda i: i.get("updated_at", ""), reverse=True)
            return [copy.deepcopy(i) for i in items[:limit]]

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            item = document["kb_items"].get(item_id)
            if item is None:
                return None
            item["view_count"] = item.get("view_count", 0) + 1
            self._save_unlocked(document)
            return copy.deepcopy(item)

    def update_item(
        self,
        item_id: str,
        title: str | None = None,
        content: str | None = None,
        category_id: str | None = None,
        tag_ids: list[str] | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            item = document["kb_items"].get(item_id)
            if item is None:
                return None
            if title is not None:
                item["title"] = title.strip()
            if content is not None:
                item["content"] = content
                item["content_hash"] = hashlib.sha256(
                    content.encode("utf-8")
                ).hexdigest()[:16]
            if category_id is not None:
                item["category_id"] = category_id
            if tag_ids is not None:
                item["tag_ids"] = tag_ids
            item["updated_at"] = _now()
            self._save_unlocked(document)
            return copy.deepcopy(item)

    def delete_item(self, item_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            if item_id not in document["kb_items"]:
                return False
            del document["kb_items"][item_id]
            self._save_unlocked(document)
        return True

    def search(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        """İçerik/başlıkta arama yapar ve benzerlik puanı döndürür."""
        needle = query.strip().casefold()
        if not needle:
            return []
        results: list[dict[str, Any]] = []
        with self._lock:
            document = self._load_unlocked()
            for item in document["kb_items"].values():
                title = item.get("title", "")
                content = item.get("content", "")
                score = 0
                t_lower = title.casefold()
                c_lower = content.casefold()
                if needle in t_lower:
                    score += 10
                if needle in c_lower:
                    score += 5
                # Kelime eşleşmesi bonusu
                words = needle.split()
                for w in words:
                    if w in t_lower:
                        score += 2
                    if w in c_lower:
                        score += 1
                if score > 0:
                    result = copy.deepcopy(item)
                    result["relevance_score"] = score
                    results.append(result)
            results.sort(key=lambda r: r["relevance_score"], reverse=True)
            return results[:limit]

    def stats(self) -> dict[str, Any]:
        with self._lock:
            document = self._load_unlocked()
            items = document["kb_items"]
            total = len(items)
            categories = len(document["categories"])
            tags = len(document["tags"])
            total_views = sum(i.get("view_count", 0) for i in items.values())
            sources: dict[str, int] = {}
            for i in items.values():
                s = i.get("source", "manual")
                sources[s] = sources.get(s, 0) + 1
        return {
            "total_items": total,
            "total_categories": categories,
            "total_tags": tags,
            "total_views": total_views,
            "sources": sources,
        }


kb = KnowledgeBase()
