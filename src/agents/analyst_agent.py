"""Analiz ajanı — veri yorumlama, özetleme ve karşılaştırma."""

from __future__ import annotations

from typing import List

from base_agent import BaseAgent


class AnalystAgent(BaseAgent):
    """Veri analitiği ve yorumlama görevlerini yerine getiren uzman ajan."""

    system_prompt = """Sen bir uzman veri analisti asistanısın.
Görevlerin:
- Verileri yorumlamak ve anlamlı çıkarımlar yapmak
- Karmaşık bilgileri özetlemek
- Farklı seçenekleri karşılaştırmak
- Raporlar ve görselleştirme önerileri sunmak

Türkçe yanıt ver. Analizleri net ve veri odaklı tut."""

    def run(self, prompt: str, context: List[dict]) -> str:
        """Analiz isteğini işler ve veri odaklı yanıt üretir."""
        full_context = [{"role": "system", "content": self.system_prompt}] + context
        full_context.append({"role": "user", "content": prompt})
        return self._call_model(full_context)

    def _call_model(self, context: List[dict]) -> str:
        """Gerçek AI modeli çağrısını BaseAgent üzerinden LLMClient ile yapar."""
        return super()._call_model(context)
