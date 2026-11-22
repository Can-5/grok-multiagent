"""Scaffold tests for the Grok Multi-Agent backend."""

import sys
import os

# Ensure the src directory is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def test_python_backend_imports():
    """The Python backend module must import without error."""
    import main  # noqa: F401
    assert main is not None


def test_create_app_returns_fastapi():
    """create_app() must return a FastAPI application instance."""
    from main import create_app

    app = create_app()
    assert app is not None
    assert app.title == "Grok Multi-Agent Backend"
