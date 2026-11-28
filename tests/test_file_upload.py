"""Tests for file upload manager."""

import os
import tempfile

from file_upload import UploadManager


def test_save_allowed_file():
    with tempfile.TemporaryDirectory() as tmp:
        um = UploadManager(upload_dir=tmp)
        path = um.save("merhaba dünya".encode("utf-8"), "not.txt")
        assert os.path.exists(path)
        with open(path, "r", encoding="utf-8") as f:
            assert f.read() == "merhaba dünya"


def test_rejects_disallowed_type():
    with tempfile.TemporaryDirectory() as tmp:
        um = UploadManager(upload_dir=tmp)
        try:
            um.save(b"x", "evil.exe")
        except ValueError as exc:
            assert "Desteklenmeyen dosya türü" in str(exc)
        else:
            raise AssertionError("ValueError expected")


def test_extract_text_and_analyze():
    with tempfile.TemporaryDirectory() as tmp:
        um = UploadManager(upload_dir=tmp)
        path = um.save(b"bu bir test metinidir. " * 10, "a.txt")
        text = um.extract_text(path)
        assert "test metinidir" in text
        analysis = um.analyze(text)
        assert "kelime" in analysis
