"""Analyst specialist agent."""

from __future__ import annotations

from base_agent import BaseAgent


class AnalystAgent(BaseAgent):
    def __init__(self, **kwargs: object) -> None:
        system_prompt = kwargs.pop(
            "system_prompt",
            "Sen bir analiz uzmanısın. Kullanıcının analiz isteklerine Türkçe yanıt ver.",
        )
        super().__init__(
            name="analyst",
            role="analyst",
            system_prompt=system_prompt,
            **kwargs,
        )

    def _call_model(self, context: list[dict[str, str]]) -> str:
        return super()._call_model(context)
