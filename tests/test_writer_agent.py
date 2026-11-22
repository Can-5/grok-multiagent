"""Tests for WriterAgent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.writer_agent import WriterAgent


def test_writer_agent_has_system_prompt():
    """WriterAgent.system_prompt boş olmamalıdır."""
    assert WriterAgent.system_prompt is not None
    assert len(WriterAgent.system_prompt) > 0


def test_writer_agent_run_returns_mock_response():
    """Test anahtarıyla çalışırken mock yanıt döndürmeli."""
    agent = WriterAgent(provider="test", model="test-model", api_key="test-key")
    result = agent.run("Bir makale yaz", [])
    assert isinstance(result, str)
    assert "WriterAgent" in result
    assert "mock" in result.lower()


def test_writer_agent_stores_config():
    """WriterAgent yapılandırma alanlarını saklamalıdır."""
    agent = WriterAgent(provider="grok", model="grok-1", api_key="sk-test")
    assert agent.provider == "grok"
    assert agent.model == "grok-1"
    assert agent.api_key == "sk-test"
