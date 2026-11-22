"""Tests for BaseAgent class."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from base_agent import BaseAgent


class _ConcreteAgent(BaseAgent):
    """Test için minimal concrete agent."""

    def run(self, prompt: str, context: list) -> str:
        return f"yanıt: {prompt}"


def test_base_agent_stores_config():
    """BaseAgent yapılandırma alanlarını saklamalıdır."""
    agent = _ConcreteAgent(provider="test", model="test-model", api_key="test-key")
    assert agent.provider == "test"
    assert agent.model == "test-model"
    assert agent.api_key == "test-key"


def test_base_agent_run_returns_string():
    """run() metodu string döndürmelidir."""
    agent = _ConcreteAgent(provider="test", model="m", api_key="k")
    result = agent.run("merhaba", [])
    assert isinstance(result, str)
    assert result == "yanıt: merhaba"


def test_base_agent_run_raises_not_implemented():
    """BaseAgent doğrudan çağrıldığında NotImplementedError fırlatmalı."""
    agent = BaseAgent(provider="test", model="m", api_key="k")
    try:
        agent.run("merhaba", [])
        assert False, "NotImplementedError bekleniyordu"
    except NotImplementedError:
        pass


def test_base_agent_is_configured():
    """is_configured() gerçek API anahtarı için True, mock için False döndürmeli."""
    agent_real = BaseAgent(provider="openai", model="gpt-4", api_key="sk-real-key")
    assert agent_real.is_configured() is True

    agent_mock = BaseAgent(provider="test", model="m", api_key="test-key")
    assert agent_mock.is_configured() is False

    agent_empty = BaseAgent(provider="test", model="m", api_key="")
    assert agent_empty.is_configured() is False
