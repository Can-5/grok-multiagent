"""Tests for AgentFactory class."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agent_registry import AgentRegistry
from agent_factory import AgentFactory


def test_factory_create_valid_agent():
    """Geçerli parametrelerle özelajan oluşturulabilmeli."""
    reg = AgentRegistry()
    factory = AgentFactory(reg)
    agent = factory.create(
        name="asistan",
        role="yardımcı",
        purpose="Genel yardım",
        system_prompt="Sen yardımsever bir asistanısın.",
        provider="test",
        model="m",
        api_key="k",
    )
    assert agent is not None
    assert reg.get("asistan") is agent


def test_factory_rejects_empty_name():
    """Boş isimle agent oluşturulamamalıdır."""
    reg = AgentRegistry()
    factory = AgentFactory(reg)
    try:
        factory.create(
            name="",
            role="r",
            purpose="p",
            system_prompt="sp",
            provider="t",
            model="m",
            api_key="k",
        )
        assert False, "ValueError bekleniyordu"
    except ValueError:
        pass


def test_factory_rejects_empty_role():
    """Boş rolle agent oluşturulamamalıdır."""
    reg = AgentRegistry()
    factory = AgentFactory(reg)
    try:
        factory.create(
            name="n",
            role="",
            purpose="p",
            system_prompt="sp",
            provider="t",
            model="m",
            api_key="k",
        )
        assert False, "ValueError bekleniyordu"
    except ValueError:
        pass


def test_factory_rejects_empty_system_prompt():
    """Boş sistem talimatıyla agent oluşturulamamalıdır."""
    reg = AgentRegistry()
    factory = AgentFactory(reg)
    try:
        factory.create(
            name="n",
            role="r",
            purpose="p",
            system_prompt="",
            provider="t",
            model="m",
            api_key="k",
        )
        assert False, "ValueError bekleniyordu"
    except ValueError:
        pass


def test_factory_list_custom_agents():
    """list_custom_agents() kayıtlı isimleri döndürmeli."""
    reg = AgentRegistry()
    factory = AgentFactory(reg)
    factory.create(
        name="a",
        role="r",
        purpose="p",
        system_prompt="sp",
        provider="t",
        model="m",
        api_key="k",
    )
    factory.create(
        name="b",
        role="r",
        purpose="p",
        system_prompt="sp",
        provider="t",
        model="m",
        api_key="k",
    )
    assert set(factory.list_custom_agents()) == {"a", "b"}
