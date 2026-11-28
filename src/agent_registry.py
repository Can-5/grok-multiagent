"""Agent registry: named agent instances."""

from __future__ import annotations

from typing import Any

from base_agent import BaseAgent


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.name] = agent

    def get(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    def list(self) -> list[dict[str, Any]]:
        return [agent.to_dict() for agent in self._agents.values()]

    def names(self) -> list[str]:
        return list(self._agents.keys())
