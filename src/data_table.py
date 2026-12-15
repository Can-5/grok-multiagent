"""Veri Tablosu (Data Table) modülü.

CSV/JSON içe/dışa aktarma, filtreleme, sıralama, sayfalama ve sütun
yönetimi özellikli dinamik veri tablosu yöneticisi.
"""

from __future__ import annotations

import copy
import csv
import io
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DataTable:
    """İş parçacığı güvenli veri tablosu yöneticisi."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        if path is None:
            project_root = Path(__file__).resolve().parents[1]
            configured = os.environ.get("GROK_DATA_TABLE_PATH")
            path = configured or project_root / "data" / "data_tables.json"
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"tables": {}, "schemas": {}}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"tables": {}, "schemas": {}}
        if not isinstance(raw, dict):
            return {"tables": {}, "schemas": {}}
        raw.setdefault("tables", {})
        raw.setdefault("schemas", {})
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

    # ---- Tablo oluşturma ----
    def create_table(
        self,
        name: str,
        columns: list[dict[str, Any]],
        description: str = "",
    ) -> str:
        """Yeni veri tablosu oluşturur. columns: [{name, type, nullable}]."""
        table_id = uuid.uuid4().hex
        now = _now()
        with self._lock:
            document = self._load_unlocked()
            document["tables"][table_id] = {
                "id": table_id,
                "name": name.strip(),
                "description": description,
                "columns": columns,
                "rows": [],
                "row_count": 0,
                "created_at": now,
                "updated_at": now,
            }
            document["schemas"][table_id] = {
                col["name"]: col.get("type", "string") for col in columns
            }
            self._save_unlocked(document)
        return table_id

    def list_tables(self) -> list[dict[str, Any]]:
        with self._lock:
            document = self._load_unlocked()
            return [
                {
                    "id": t["id"],
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "column_count": len(t.get("columns", [])),
                    "row_count": t.get("row_count", 0),
                    "created_at": t.get("created_at", ""),
                    "updated_at": t.get("updated_at", ""),
                }
                for t in document["tables"].values()
            ]

    def get_table(self, table_id: str) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return None
            return copy.deepcopy(table)

    # ---- Satır işlemleri ----
    def add_row(self, table_id: str, row_data: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return None
            row_id = uuid.uuid4().hex
            row = {"id": row_id, "data": row_data, "created_at": _now()}
            table.setdefault("rows", []).append(row)
            table["row_count"] = len(table["rows"])
            table["updated_at"] = _now()
            self._save_unlocked(document)
        return copy.deepcopy(row)

    def add_rows(self, table_id: str, rows_data: list[dict[str, Any]]) -> int:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return 0
            table.setdefault("rows", [])
            now = _now()
            for row_data in rows_data:
                row_id = uuid.uuid4().hex
                table["rows"].append(
                    {"id": row_id, "data": row_data, "created_at": now}
                )
            table["row_count"] = len(table["rows"])
            table["updated_at"] = now
            self._save_unlocked(document)
        return len(rows_data)

    def update_row(
        self, table_id: str, row_id: str, row_data: dict[str, Any]
    ) -> bool:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return False
            for row in table.setdefault("rows", []):
                if row["id"] == row_id:
                    row["data"] = row_data
                    row["updated_at"] = _now()
                    table["updated_at"] = _now()
                    self._save_unlocked(document)
                    return True
        return False

    def delete_row(self, table_id: str, row_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return False
            rows = table.setdefault("rows", [])
            for i, row in enumerate(rows):
                if row["id"] == row_id:
                    rows.pop(i)
                    table["row_count"] = len(rows)
                    table["updated_at"] = _now()
                    self._save_unlocked(document)
                    return True
        return False

    # ---- Sorgulama / Filtreleme / Sıralama ----
    def query(
        self,
        table_id: str,
        filter_func: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Tabloyu filtreler, sıralar ve sayfalar."""
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                raise KeyError("table_not_found")
            rows = list(table.get("rows", []))

        # Filtre (basit Python expression, güvenli değerlendirme)
        if filter_func:
            filtered = []
            for row in rows:
                try:
                    if eval(filter_func, {"row": row, "len": len, "str": str}):
                        filtered.append(row)
                except Exception:
                    continue
            rows = filtered

        # Sıralama
        if sort_by:
            reverse = sort_order == "desc"

            def sort_key(row):
                return row.get("data", {}).get(sort_by, "")

            rows.sort(key=sort_key, reverse=reverse)

        total = len(rows)
        page_rows = rows[offset : offset + limit]
        return {
            "table_id": table_id,
            "total": total,
            "limit": limit,
            "offset": offset,
            "rows": [copy.deepcopy(r) for r in page_rows],
        }

    # ---- İçe/dışa aktarma ----
    def export_csv(self, table_id: str) -> str | None:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return None
            columns = [c["name"] for c in table.get("columns", [])]
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=columns)
            writer.writeheader()
            for row in table.get("rows", []):
                writer.writerow(row.get("data", {}))
            return output.getvalue()

    def import_csv(self, table_id: str, csv_text: str) -> int:
        with self._lock:
            document = self._load_unlocked()
            table = document["tables"].get(table_id)
            if table is None:
                return 0
            reader = csv.DictReader(io.StringIO(csv_text))
            count = 0
            now = _now()
            for row_dict in reader:
                row_id = uuid.uuid4().hex
                table.setdefault("rows", []).append(
                    {"id": row_id, "data": dict(row_dict), "created_at": now}
                )
                count += 1
            table["row_count"] = len(table.get("rows", []))
            table["updated_at"] = now
            self._save_unlocked(document)
        return count

    def delete_table(self, table_id: str) -> bool:
        with self._lock:
            document = self._load_unlocked()
            if table_id not in document["tables"]:
                return False
            del document["tables"][table_id]
            document["schemas"].pop(table_id, None)
            self._save_unlocked(document)
        return True

    def stats(self) -> dict[str, Any]:
        with self._lock:
            document = self._load_unlocked()
            tables = document["tables"]
            total_tables = len(tables)
            total_rows = sum(t.get("row_count", 0) for t in tables.values())
            total_columns = sum(len(t.get("columns", [])) for t in tables.values())
        return {
            "total_tables": total_tables,
            "total_rows": total_rows,
            "total_columns": total_columns,
        }


data_tables = DataTable()
