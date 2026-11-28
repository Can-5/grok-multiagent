"""Base agent with LLMClient wiring and mock fallback."""

from __future__ import annotations

import asyncio
from typing import Any

from llm_client import LLMClient


class BaseAgent:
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
        self.name = name
        self.role = role
        self.system_prompt = system_prompt
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.llm_client: LLMClient | None = None
        if provider:
            self.llm_client = LLMClient(
                provider=provider, api_key=api_key, base_url=base_url, model=model
            )

    def is_configured(self) -> bool:
        return self.llm_client is not None and bool(self.api_key)

    def _call_model(self, context: list[dict[str, str]]) -> str:
        if not self.is_configured():
            return self._mock(context)
        try:
            return asyncio.run(self.llm_client.complete(context))
        except Exception:  # noqa: BLE001
            return self._mock(context)

    def _mock(self, context: list[dict[str, str]]) -> str:
        last = context[-1].get("content", "") if context else ""
        return (
            f"[Mock - {self.name}] '{last[:60]}...' alındı. "
            f"{self.system_prompt[:40]}... çerçevesinde örnek yanıt."
        )

    def run(
        self,
        user_message: str,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        context = [{"role": "system", "content": self.system_prompt}]
        if history:
            context.extend(history)
        context.append({"role": "user", "content": user_message})
        return self._call_model(context)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "role": self.role,
            "system_prompt": self.system_prompt,
            "provider": self.provider,
            "model": self.model,
            "configured": self.is_configured(),
        }
