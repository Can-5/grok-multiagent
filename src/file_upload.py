"""Dosya yükleme ve metin çıkarma / analiz."""

from __future__ import annotations

import os
from typing import Any

UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "data", "uploads"
)
ALLOWED_EXTENSIONS = {
    ".txt",
    ".md",
    ".py",
    ".js",
    ".ts",
    ".json",
    ".csv",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


class UploadManager:
    def __init__(self, upload_dir: str = UPLOAD_DIR) -> None:
        self.upload_dir = upload_dir
        os.makedirs(self.upload_dir, exist_ok=True)

    def allowed(self, filename: str) -> bool:
        _, ext = os.path.splitext(filename)
        return ext.lower() in ALLOWED_EXTENSIONS

    def save(self, file_bytes: bytes, filename: str) -> str:
        if not self.allowed(filename):
            raise ValueError("Desteklenmeyen dosya türü.")
        if len(file_bytes) > MAX_FILE_SIZE:
            raise ValueError("Dosya çok büyük (maksimum 10 MB).")
        safe = os.path.basename(filename)
        path = os.path.join(self.upload_dir, safe)
        with open(path, "wb") as f:
            f.write(file_bytes)
        return path

    def extract_text(self, path: str) -> str:
        _, ext = os.path.splitext(path)
        ext = ext.lower()
        if ext in {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv"}:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        if ext == ".pdf":
            return "[PDF dosyası: metin çıkarma için ek kütüphane gerekli.]"
        if ext in {".png", ".jpg", ".jpeg", ".webp"}:
            return "[Görsel dosyası: görsel analiz metin çıkarmamaktadır.]"
        return ""

    def analyze(self, text: str) -> str:
        if not text.strip():
            return "Analiz edilebilir içerik bulunamadı."
        words = len(text.split())
        preview = text.strip().replace("\n", " ")[:300]
        return f"İçerik özeti ({words} kelime): {preview}..."


upload_manager = UploadManager()
