"""Tests for CustomAgent and AgentFactory."""

from agent_factory import AgentFactory
from agent_registry import AgentRegistry
from custom_agent import CustomAgent


def test_custom_agent_creation():
    agent = CustomAgent(
        name="diger",
        role="yardımcı",
        system_prompt="Sen yardımcı bir agentsin.",
    )
    assert agent.name == "diger"
    assert agent.role == "yardımcı"


def test_custom_agent_empty_name_raises():
    try:
        CustomAgent(name="", role="r", system_prompt="p")
    except ValueError:
        pass
    else:
        raise AssertionError("ValueError expected")


def test_factory_create_custom():
    agent = AgentFactory.create(
        name="özel",
        role="danışman",
        system_prompt="Sen bir danışmansın.",
        agent_type="custom",
    )
    assert isinstance(agent, CustomAgent)
    assert agent.name == "özel"


def test_factory_register_defaults():
    reg = AgentRegistry()
    AgentFactory.register_defaults(reg)
    names = reg.names()
    for expected in ("code", "research", "writer", "analyst"):
        assert expected in names
