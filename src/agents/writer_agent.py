"""Writer specialist agent."""

from __future__ import annotations

from base_agent import BaseAgent


class WriterAgent(BaseAgent):
    def __init__(self, **kwargs: object) -> None:
        system_prompt = kwargs.pop(
            "system_prompt",
            "Sen bir yazım uzmanısın. Kullanıcının yazım isteklerine Türkçe yanıt ver.",
        )
        super().__init__(
            name="writer",
            role="writer",
            system_prompt=system_prompt,
            **kwargs,
        )

    def _call_model(self, context: list[dict[str, str]]) -> str:
        return super()._call_model(context)
