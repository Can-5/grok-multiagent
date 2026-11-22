"""Ajan kayıt defteri.

Ajanları isim altında kaydeder ve istendiğinde döndürür.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from base_agent import BaseAgent


class AgentRegistry:
    """Ajanların merkezi kayıt defteri."""

    def __init__(self) -> None:
        self._agents: Dict[str, BaseAgent] = {}

    def register(self, name: str, agent: BaseAgent) -> None:
        """Bir ajanı belirtilen isimle kaydeder."""
        self._agents[name] = agent

    def get(self, name: str) -> Optional[BaseAgent]:
        """İsimle ajanı döndürür, yoksa None."""
        return self._agents.get(name)

    def names(self) -> List[str]:
        """Kayıtlı tüm ajan isimlerini döndürür."""
        return list(self._agents.keys())
