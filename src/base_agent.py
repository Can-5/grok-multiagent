"""Temel ajan sınıfı ve arabirimleri.

Her ajanın `BaseAgent` sınıfından miras alması beklenir.
`run(prompt, context)` metodu alt sınıflarda implement edilmelidir.
"""

from __future__ import annotations

from typing import Any, List


class BaseAgent:
    """Tüm ajanların base sınıfı.

    Attributes:
        provider: AI model sağlayıcı adı (openai, anthropic, grok, local)
        model: Model adı
        api_key: API anahtarı
    """

    system_prompt: str = ""

    def __init__(self, provider: str, model: str, api_key: str) -> None:
        self.provider = provider
        self.model = model
        self.api_key = api_key

    def run(self, prompt: str, context: List[dict]) -> str:
        """Kullanıcı isteğini işleyip yanıt üretir.

        Alt sınıflar bu metodu override etmelidir.
        """
        raise NotImplementedError(
            f"{type(self).__name__}.run() implement edilmemiş"
        )

    def is_configured(self) -> bool:
        """API anahtarı yapılandırılmış mı?"""
        return bool(self.api_key and self.api_key not in ("", "mock-key", "test-key"))
