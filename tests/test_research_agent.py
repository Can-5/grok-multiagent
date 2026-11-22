"""Tests for ResearchAgent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.research_agent import ResearchAgent


def test_research_agent_has_system_prompt():
    """ResearchAgent.system_prompt boş olmamalıdır."""
    assert ResearchAgent.system_prompt is not None
    assert len(ResearchAgent.system_prompt) > 0


def test_research_agent_run_returns_mock_response():
    """Test anahtarıyla çalışırken mock yanıt döndürmeli."""
    agent = ResearchAgent(provider="test", model="test-model", api_key="test-key")
    result = agent.run("İklim değişikliği araştır", [])
    assert isinstance(result, str)
    assert "ResearchAgent" in result
    assert "mock" in result.lower()


def test_research_agent_stores_config():
    """ResearchAgent yapılandırma alanlarını saklamalıdır."""
    agent = ResearchAgent(provider="anthropic", model="claude-3", api_key="sk-test")
    assert agent.provider == "anthropic"
    assert agent.model == "claude-3"
    assert agent.api_key == "sk-test"
