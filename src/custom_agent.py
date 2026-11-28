"""User-defined custom agent."""

from __future__ import annotations

from base_agent import BaseAgent


class CustomAgent(BaseAgent):
    def __init__(
        self,
        name: str,
        role: str,
        system_prompt: str,
        provider: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        if not name or not name.strip():
            raise ValueError("Agent ismi boş olamaz.")
        if not role or not role.strip():
            raise ValueError("Agent rolü boş olamaz.")
        if not system_prompt or not system_prompt.strip():
            raise ValueError("Agent sistem talimatı boş olamaz.")
        super().__init__(
            name=name.strip(),
            role=role.strip(),
            system_prompt=system_prompt.strip(),
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            model=model,
        )
