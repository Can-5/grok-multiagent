"""Tests for SupervisorAgent."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from supervisor import SupervisorAgent


class _DummyAgent:
    """Minimal dummy agent for registry simulation."""


def test_supervisor_routes_to_code_agent():
    """Kod ile ilgili mesaj code ajanına yönlendirilmeli."""
    sup = SupervisorAgent()
    agents = {"code": _DummyAgent()}
    agent_name, reasoning = sup.route("Bir Python fonksiyonu yaz", agents)
    assert agent_name == "code"
    assert "code" in reasoning.lower()


def test_supervisor_routes_to_research_agent():
    """Araştırma ile ilgili mesaj research ajanına yönlendirilmeli."""
    sup = SupervisorAgent()
    agents = {"research": _DummyAgent()}
    agent_name, reasoning = sup.route("İklim değişikliği hakkında araştır", agents)
    assert agent_name == "research"


def test_supervisor_routes_to_writer_agent():
    """Yazma ile ilgili mesaj writer ajanına yönlendirilmeli."""
    sup = SupervisorAgent()
    agents = {"writer": _DummyAgent()}
    agent_name, reasoning = sup.route("Bir makale yaz", agents)
    assert agent_name == "writer"


def test_supervisor_routes_to_analyst_agent():
    """Analiz ile ilgili mesaj analyst ajanına yönlendirilmeli."""
    sup = SupervisorAgent()
    agents = {"analyst": _DummyAgent()}
    agent_name, reasoning = sup.route("Satış verilerini analiz et", agents)
    assert agent_name == "analyst"


def test_supervisor_asks_clarification_when_ambiguous():
    """Belirsiz mesaj için clarify dönmeli."""
    sup = SupervisorAgent()
    agent_name, reasoning = sup.route("bir şey yap", {})
    assert agent_name == "clarify"
    assert "yardım" in reasoning.lower() or "nasıl" in reasoning.lower()


def test_supervisor_empty_message_asks_clarification():
    """Boş mesaj için clarify dönmeli."""
    sup = SupervisorAgent()
    agent_name, reasoning = sup.route("", {})
    assert agent_name == "clarify"
