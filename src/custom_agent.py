"""Kullanıcı tarafından tanımlanan özelajan sınıfı."""

from __future__ import annotations

from typing import List

from base_agent import BaseAgent


class CustomAgent(BaseAgent):
    """Kullanıcının kendi tanımladığı rol ve talimata sahip ajan."""

    def __init__(
        self,
        name: str,
        role: str,
        purpose: str,
        system_prompt: str,
        provider: str,
        model: str,
        api_key: str,
    ) -> None:
        super().__init__(provider=provider, model=model, api_key=api_key)
        self.name = name
        self.role = role
        self.purpose = purpose
        self.system_prompt = system_prompt

    def run(self, prompt: str, context: List[dict]) -> str:
        """Kullanıcının tanımladığı talimatlarla yanıt üretir."""
        full_context = [{"role": "system", "content": self.system_prompt}] + context
        full_context.append({"role": "user", "content": prompt})
        return self._call_model(full_context)

    def _call_model(self, context: List[dict]) -> str:
        """Gerçek AI modeli çağrısını yapar; yoksa mock yanıt döndürür."""
        if not self.api_key or self.api_key == "test-key":
            last_user = next(
                (m["content"] for m in reversed(context) if m.get("role") == "user"),
                "",
            )
            return (
                f"[CustomAgent:{self.name} - mock] '{last_user}' isteği için "
                f"{self.role} olarak yanıt:\n\n"
                f"Amaç: {self.purpose}\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )
        raise NotImplementedError("Gerçek model entegrasyonu henüz eklenmedi")
