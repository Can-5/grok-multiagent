"""Tests for AgentRegistry class."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from base_agent import BaseAgent
from agent_registry import AgentRegistry


class _DummyAgent(BaseAgent):
    def run(self, prompt: str, context: list) -> str:
        return "dummy"


def test_registry_register_and_get():
    """register() ile eklenen ajan get() ile alınabilmeli."""
    reg = AgentRegistry()
    agent = _DummyAgent(provider="test", model="m", api_key="k")
    reg.register("test", agent)
    assert reg.get("test") is agent


def test_registry_get_missing_returns_none():
    """Kayıtlı olmayan isim için get() None döndürmeli."""
    reg = AgentRegistry()
    assert reg.get("yok") is None


def test_registry_names():
    """names() tüm kayıtlı isimleri döndürmeli."""
    reg = AgentRegistry()
    reg.register("a", _DummyAgent(provider="t", model="m", api_key="k"))
    reg.register("b", _DummyAgent(provider="t", model="m", api_key="k"))
    assert set(reg.names()) == {"a", "b"}
