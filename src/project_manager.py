"""Proje Bağlantısı (Project Manager) modülü.

Proje oluşturma, oturum bağlantısı, dosya ekleme, görev yönetimi,
ileri durumu takımı ve dışa/İçe aktarma işlemlerini sağlar.
"""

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


class ProjectManager:
    """İş parçacığı güvenli proje yöneticisi."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        if path is None:
            project_root = Path(__file__).resolve().parents[1]
            configured = os.environ.get("GROK_PROJECTS_PATH")
            path = configured or project_root / "data" / "projects.json"
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"projects": {}, "project_sessions": {}, "project_files": {}, "project_tasks": {}}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"projects": {}, "project_sessions": {}, "project_files": {}, "project_tasks": {}}
        if not isinstance(raw, dict):
            return {"projects": {}, "project_sessions": {}, "project_files": {}, "project_tasks": {}}
        raw.setdefault("projects", {})
        raw.setdefault("project_sessions", {})
        raw.setdefault("project_files", {})
        raw.setdefault("project_tasks", {})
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

    # ---- Proje işlemleri ----
    def create_project(
        self,
        name: str,
        description: str = "",
        owner: str = "user",
    ) -> str:
        project_id = uuid.uuid4().hex
        now = _now()
        with self._lock:
            document = self._load_unlocked()
            document["projects"][project_id] = {
                "id": project_id,
                "name": name.strip(),
                "description": description,
                "owner": owner,
                "status": "active",
                "created_at": now,
                "updated_at": now,
                "session_count": 0,
                "file_count": 0,
                "task_count": 0,
                "progress": 0,
            }
            self._save_unlocked(document)
        return project_id

    def list_projects(self) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return sorted(
                document["projects"].values(),
                key=lambda p: p.get("updated_at", ""),
                reverse=True,
            )

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            project = document["projects"].get(project_id)
            if project is None:
                return None
            return copy.deepcopy(project)

    def update_project(
        self,
        project_id: str,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            project = document["projects"].get(project_id)
            if project is None:
                return None
            if name is not None:
                project["name"] = name.strip()
            if description is not None:
                project["description"] = description
            if status is not None:
                project["status"] = status
            project["updated_at"] = _now()
            self._save_unlocked(document)
            return copy.deepcopy(project)

    def delete_project(self, project_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            if project_id not in document["projects"]:
                return False
            # İlişkili verileri temizle
            sessions = [
                s_id
                for s_id, p_id in document["project_sessions"].items()
                if p_id == project_id
            ]
            for s_id in sessions:
                del document["project_sessions"][s_id]
            files = [
                f_id
                for f_id, p_id in document["project_files"].items()
                if p_id == project_id
            ]
            for f_id in files:
                del document["project_files"][f_id]
            tasks = [
                t_id
                for t_id, p_id in document["project_tasks"].items()
                if p_id == project_id
            ]
            for t_id in tasks:
                del document["project_tasks"][t_id]
            del document["projects"][project_id]
            self._save_unlocked(document)
        return True

    # ---- Proje-Oturum bağlantısı ----
    def link_session(self, project_id: str, session_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            if project_id not in document["projects"]:
                return False
            document["project_sessions"][session_id] = project_id
            document["projects"][project_id]["session_count"] = len(
                [
                    s
                    for s, p in document["project_sessions"].items()
                    if p == project_id
                ]
            )
            document["projects"][project_id]["updated_at"] = _now()
            self._save_unlocked(document)
        return True

    def unlink_session(self, session_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            project_id = document["project_sessions"].pop(session_id, None)
            if project_id is None:
                return False
            if project_id in document["projects"]:
                document["projects"][project_id]["session_count"] = len(
                    [
                        s
                        for s, p in document["project_sessions"].items()
                        if p == project_id
                    ]
                )
                document["projects"][project_id]["updated_at"] = _now()
                self._save_unlocked(document)
        return True

    def get_project_sessions(self, project_id: str) -> list[str]:
        with self._lock:
            document = self._load_unlocked()
            return [
                s_id
                for s_id, p_id in document["project_sessions"].items()
                if p_id == project_id
            ]

    # ---- Proje dosyaları ----
    def add_file(
        self,
        project_id: str,
        file_name: str,
        file_path: str,
        file_type: str = "",
    ) -> str | None:
        with self._lock:
            document = self._load_unlocked()
            if project_id not in document["projects"]:
                return None
            file_id = uuid.uuid4().hex
            now = _now()
            document["project_files"][file_id] = {
                "id": file_id,
                "project_id": project_id,
                "file_name": file_name,
                "file_path": file_path,
                "file_type": file_type,
                "uploaded_at": now,
            }
            document["projects"][project_id]["file_count"] = len(
                [
                    f
                    for f in document["project_files"].values()
                    if f["project_id"] == project_id
                ]
            )
            document["projects"][project_id]["updated_at"] = now
            self._save_unlocked(document)
        return file_id

    def get_project_files(self, project_id: str) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return [
                copy.deepcopy(f)
                for f in document["project_files"].values()
                if f["project_id"] == project_id
            ]

    # ---- Proje görevleri ----
    def add_task(
        self,
        project_id: str,
        title: str,
        description: str = "",
        status: str = "todo",
        assignee: str = "",
    ) -> str | None:
        with self._lock:
            document = self._load_unlocked()
            if project_id not in document["projects"]:
                return None
            task_id = uuid.uuid4().hex
            now = _now()
            document["project_tasks"][task_id] = {
                "id": task_id,
                "project_id": project_id,
                "title": title.strip(),
                "description": description,
                "status": status,
                "assignee": assignee,
                "created_at": now,
                "updated_at": now,
            }
            document["projects"][project_id]["task_count"] = len(
                [
                    t
                    for t in document["project_tasks"].values()
                    if t["project_id"] == project_id
                ]
            )
            document["projects"][project_id]["updated_at"] = now
            self._recalculate_progress(document, project_id)
            self._save_unlocked(document)
        return task_id

    def update_task(
        self,
        task_id: str,
        title: str | None = None,
        description: str | None = None,
        status: str | None = None,
        assignee: str | None = None,
    ) -> bool:
        with self._lock:
            document = self._load_unlocked()
            task = document["project_tasks"].get(task_id)
            if task is None:
                return False
            if title is not None:
                task["title"] = title.strip()
            if description is not None:
                task["description"] = description
            if status is not None:
                task["status"] = status
            if assignee is not None:
                task["assignee"] = assignee
            task["updated_at"] = _now()
            project_id = task["project_id"]
            self._recalculate_progress(document, project_id)
            document["projects"][project_id]["updated_at"] = _now()
            self._save_unlocked(document)
        return True

    def get_project_tasks(self, project_id: str) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return [
                copy.deepcopy(t)
                for t in document["project_tasks"].values()
                if t["project_id"] == project_id
            ]

    def delete_task(self, task_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            task = document["project_tasks"].get(task_id)
            if task is None:
                return False
            project_id = task["project_id"]
            del document["project_tasks"][task_id]
            self._recalculate_progress(document, project_id)
            document["projects"][project_id]["task_count"] = len(
                [
                    t
                    for t in document["project_tasks"].values()
                    if t["project_id"] == project_id
                ]
            )
            document["projects"][project_id]["updated_at"] = _now()
            self._save_unlocked(document)
        return True

    def _recalculate_progress(self, document: dict[str, Any], project_id: str) -> None:
        tasks = [
            t
            for t in document["project_tasks"].values()
            if t["project_id"] == project_id
        ]
        if not tasks:
            document["projects"][project_id]["progress"] = 0
            return
        done = sum(1 for t in tasks if t.get("status") == "done")
        document["projects"][project_id]["progress"] = int(round(done / len(tasks) * 100))

    def stats(self) -> dict[str, Any]:
        with self._lock:
            document = self._load_unlocked()
            projects = document["projects"]
            total_projects = len(projects)
            active = sum(1 for p in projects.values() if p.get("status") == "active")
            completed = sum(1 for p in projects.values() if p.get("status") == "completed")
            total_sessions = len(document["project_sessions"])
            total_files = len(document["project_files"])
            total_tasks = len(document["project_tasks"])
            avg_progress = (
                round(
                    sum(p.get("progress", 0) for p in projects.values())
                    / max(total_projects, 1)
                )
                if total_projects
                else 0
            )
        return {
            "total_projects": total_projects,
            "active_projects": active,
            "completed_projects": completed,
            "total_sessions": total_sessions,
            "total_files": total_files,
            "total_tasks": total_tasks,
            "average_progress": avg_progress,
        }


projects = ProjectManager()
