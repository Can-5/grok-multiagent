"""Araştırma ajanı — web arama, bilgi toplama ve kaynak değerlendirme."""

from __future__ import annotations

from typing import List

from base_agent import BaseAgent


class ResearchAgent(BaseAgent):
    """Araştırma ve bilgi toplama görevlerini yerine getiren uzman ajan."""

    system_prompt = """Sen bir uzman araştırma asistanısın.
Görevlerin:
- Kullanıcıya doğru ve güncel bilgi toplamak
- Kaynakları değerlendirmek ve güvenilir referanslar sunmak
- Karmaşık konuları sade ve anlaşılır bir şekilde açıklamak
- Farklı bakış açılarını karşılaştırmak

Türkçe yanıt ver. Kaynaklara atıfta bulun."""

    def run(self, prompt: str, context: List[dict]) -> str:
        """Araştırma isteğini işler ve bilgi odaklı yanıt üretir."""
        full_context = [{"role": "system", "content": self.system_prompt}] + context
        full_context.append({"role": "user", "content": prompt})
        return self._call_model(full_context)

    def _call_model(self, context: List[dict]) -> str:
        """Gerçek AI modeli çağrısını BaseAgent üzerinden LLMClient ile yapar."""
        return super()._call_model(context)
