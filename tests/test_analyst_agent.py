"""Tests for AnalystAgent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.analyst_agent import AnalystAgent


def test_analyst_agent_has_system_prompt():
    """AnalystAgent.system_prompt boş olmamalıdır."""
    assert AnalystAgent.system_prompt is not None
    assert len(AnalystAgent.system_prompt) > 0


def test_analyst_agent_run_returns_mock_response():
    """Test anahtarıyla çalışırken mock yanıt döndürmeli."""
    agent = AnalystAgent(provider="test", model="test-model", api_key="test-key")
    result = agent.run("Satış verilerini analiz et", [])
    assert isinstance(result, str)
    assert "AnalystAgent" in result
    assert "mock" in result.lower()


def test_analyst_agent_stores_config():
    """AnalystAgent yapılandırma alanlarını saklamalıdır."""
    agent = AnalystAgent(provider="local", model="llama-3", api_key="local-key")
    assert agent.provider == "local"
    assert agent.model == "llama-3"
    assert agent.api_key == "local-key"
