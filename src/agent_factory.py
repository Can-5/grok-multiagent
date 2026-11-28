"""Agent factory: creates and validates agent instances."""

from __future__ import annotations

from typing import Any

from agent_registry import AgentRegistry
from agents.analyst_agent import AnalystAgent
from base_agent import BaseAgent
from agents.code_agent import CodeAgent
from custom_agent import CustomAgent
from supervisor import SupervisorAgent
from agents.research_agent import ResearchAgent
from agents.writer_agent import WriterAgent


class AgentFactory:
    @staticmethod
    def create(
        name: str,
        role: str,
        system_prompt: str,
        provider: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        agent_type: str = "custom",
    ) -> BaseAgent:
        if agent_type == "custom":
            return CustomAgent(
                name=name,
                role=role,
                system_prompt=system_prompt,
                provider=provider,
                api_key=api_key,
                base_url=base_url,
                model=model,
            )
        raise ValueError(f"Bilinmeyen agent türü: {agent_type}")

    @staticmethod
    def register_defaults(registry: AgentRegistry) -> None:
        defaults: list[BaseAgent] = [
            CodeAgent(),
            ResearchAgent(),
            WriterAgent(),
            AnalystAgent(),
            SupervisorAgent(),
        ]
        for agent in defaults:
            registry.register(agent)
