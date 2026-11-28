"""Tests for specialist agents."""

import pytest

from agents.analyst_agent import AnalystAgent
from agents.code_agent import CodeAgent
from agents.research_agent import ResearchAgent
from agents.writer_agent import WriterAgent
from llm_client import LLMClient


def test_specialist_run_returns_string():
    agents = [CodeAgent(), ResearchAgent(), WriterAgent(), AnalystAgent()]
    for agent in agents:
        result = agent.run("merhaba")
        assert isinstance(result, str)
        assert len(result) > 0


def test_specialist_names():
    assert CodeAgent().name == "code"
    assert ResearchAgent().name == "research"
    assert WriterAgent().name == "writer"
    assert AnalystAgent().name == "analyst"


def test_specialist_delegates_to_super(monkeypatch):
    async def fake_complete(self, messages):  # noqa: ARG001
        return "delegated response"

    monkeypatch.setattr(LLMClient, "complete", fake_complete)
    agent = CodeAgent(provider="openai", api_key="sk-test")
    assert agent.is_configured()
    result = agent.run("merhaba")
    assert isinstance(result, str)
