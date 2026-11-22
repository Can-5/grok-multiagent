"""Tests for CustomAgent class."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from custom_agent import CustomAgent


def test_custom_agent_stores_all_fields():
    """CustomAgent tüm alanları saklamalıdır."""
    agent = CustomAgent(
        name="asistan",
        role="yardımcı",
        purpose="Kullanıcıya genel yardım etmek",
        system_prompt="Sen yardımsever bir asistanısın.",
        provider="test",
        model="test-model",
        api_key="test-key",
    )
    assert agent.name == "asistan"
    assert agent.role == "yardımcı"
    assert agent.purpose == "Kullanıcıya genel yardım etmek"
    assert agent.system_prompt == "Sen yardımsever bir asistanısın."


def test_custom_agent_run_returns_mock_response():
    """Test anahtarıyla mock yanıt döndürmeli."""
    agent = CustomAgent(
        name="test",
        role="test",
        purpose="test",
        system_prompt="Sen bir test ajansısın.",
        provider="test",
        model="m",
        api_key="test-key",
    )
    result = agent.run("merhaba", [])
    assert isinstance(result, str)
    assert "CustomAgent" in result
    assert "mock" in result.lower()
