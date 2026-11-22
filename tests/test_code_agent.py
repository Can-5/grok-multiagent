"""Tests for CodeAgent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.code_agent import CodeAgent


def test_code_agent_has_system_prompt():
    """CodeAgent.system_prompt boş olmamalıdır."""
    assert CodeAgent.system_prompt is not None
    assert len(CodeAgent.system_prompt) > 0


def test_code_agent_run_returns_mock_response():
    """Test anahtarıyla çalışırken mock yanıt döndürmeli."""
    agent = CodeAgent(provider="test", model="test-model", api_key="test-key")
    result = agent.run("Bir Python fonksiyonu yaz", [])
    assert isinstance(result, str)
    assert "CodeAgent" in result
    assert "mock" in result.lower()


def test_code_agent_stores_config():
    """CodeAgent yapılandırma alanlarını saklamalıdır."""
    agent = CodeAgent(provider="openai", model="gpt-4", api_key="sk-test")
    assert agent.provider == "openai"
    assert agent.model == "gpt-4"
    assert agent.api_key == "sk-test"
