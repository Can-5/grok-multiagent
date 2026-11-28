"""Tests for BaseAgent."""

from base_agent import BaseAgent


def test_base_agent_not_configured_without_provider():
    agent = BaseAgent(name="x", role="r", system_prompt="p")
    assert not agent.is_configured()


def test_base_agent_configured_with_provider_and_key():
    agent = BaseAgent(
        name="x", role="r", system_prompt="p",
        provider="openai", api_key="sk-test",
    )
    assert agent.is_configured()


def test_base_agent_run_returns_mock_when_unconfigured():
    agent = BaseAgent(name="code", role="dev", system_prompt="yaz kod")
    result = agent.run("merhaba")
    assert isinstance(result, str)
    assert "Mock" in result or "mock" in result.lower()


def test_to_dict_contains_keys():
    agent = BaseAgent(name="a", role="r", system_prompt="p")
    d = agent.to_dict()
    for key in ("name", "role", "system_prompt", "provider", "model", "configured"):
        assert key in d
