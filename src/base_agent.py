"""Temel ajan sınıfı ve arabirimleri.

Her ajanın `BaseAgent` sınıfından miras alması beklenir.
`run(prompt, context)` metodu alt sınıflarda implement edilmelidir.
"""

from __future__ import annotations

import asyncio
from typing import Any, List

from llm_client import LLMClient


class BaseAgent:
    """Tüm ajanların base sınıfı.

    Attributes:
        provider: AI model sağlayıcı adı (openai, anthropic, grok, nvidia, ollama)
        model: Model adı
        api_key: API anahtarı
        base_url: Özel base URL (NVIDIA NIM vb. için)
        llm_client: Gerçek AI modeli çağrıları için istemci
    """

    system_prompt: str = ""

    def __init__(
        self,
        provider: str,
        model: str,
        api_key: str,
        base_url: str | None = None,
    ) -> None:
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.llm_client = LLMClient(
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            model=model,
        )

    def run(self, prompt: str, context: List[dict]) -> str:
        """Kullanıcı isteğini işleyip yanıt üretir.

        Alt sınıflar bu metodu override etmelidir.
        """
        raise NotImplementedError(
            f"{type(self).__name__}.run() implement edilmemiş"
        )

    def _call_model(self, context: List[dict]) -> str:
        """Gerçek AI modeli çağrısını yapar; yapılandırılmamışsa mock yanıt döner."""
        if not self.is_configured():
            last_user = next(
                (m["content"] for m in reversed(context) if m.get("role") == "user"),
                "",
            )
            return (
                f"[{type(self).__name__} - mock] '{last_user}' isteği için yanıt:\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )

        try:
            return asyncio.run(self.llm_client.complete(context))
        except Exception as exc:  # noqa: BLE001
            return f"Hata: Model çağrısı başarısız oldu ({exc})."

    def is_configured(self) -> bool:
        """API anahtarı yapılandırılmış mı?"""
        return bool(self.api_key and self.api_key not in ("", "mock-key", "test-key"))
