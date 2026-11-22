"""Özelajan oluşturma fabrikası.

Kullanıcı-defined ajanları doğrulayıp AgentRegistry'ye kaydeder.
"""

from __future__ import annotations

from typing import Optional

from agent_registry import AgentRegistry
from custom_agent import CustomAgent


class AgentFactory:
    """Özelajan örnekleri oluşturan ve kaydeden fabrika."""

    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry

    def create(
        self,
        name: str,
        role: str,
        purpose: str,
        system_prompt: str,
        provider: str,
        model: str,
        api_key: str,
    ) -> CustomAgent:
        """Yeni bir özelajan oluşturur ve kaydeder.

        Raises:
            ValueError: name, role veya system_prompt boşsa.
        """
        if not name or not name.strip():
            raise ValueError("Ajan ismi boş olamaz.")
        if not role or not role.strip():
            raise ValueError("Rol boş olamaz.")
        if not system_prompt or not system_prompt.strip():
            raise ValueError("Sistem talimatı boş olamaz.")

        agent = CustomAgent(
            name=name.strip(),
            role=role.strip(),
            purpose=purpose.strip(),
            system_prompt=system_prompt.strip(),
            provider=provider,
            model=model,
            api_key=api_key,
        )
        self.registry.register(name.strip(), agent)
        return agent

    def list_custom_agents(self) -> list[str]:
        """Kayıtlı tüm özelajan isimlerini döndürür."""
        return self.registry.names()
