"""Tests for AgentRegistry."""

from agent_registry import AgentRegistry
from base_agent import BaseAgent


def test_register_and_get():
    reg = AgentRegistry()
    agent = BaseAgent(name="a", role="r", system_prompt="p")
    reg.register(agent)
    assert reg.get("a") is agent
    assert reg.get("yok") is None


def test_list_and_names():
    reg = AgentRegistry()
    reg.register(BaseAgent(name="b", role="r", system_prompt="p"))
    reg.register(BaseAgent(name="a", role="r", system_prompt="p"))
    names = reg.names()
    assert "a" in names and "b" in names
    listed = reg.list()
    assert len(listed) == 2
