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
        """Gerçek AI modeli çağrısını yapar; yoksa mock yanıt döndürür."""
        if not self.api_key or self.api_key == "test-key":
            last_user = next(
                (m["content"] for m in reversed(context) if m.get("role") == "user"),
                "",
            )
            return (
                f"[AnalystAgent - mock] '{last_user}' analizi:\n\n"
                "- Ana bulgu: Veriler incelenerek önemli desenler tespit edildi.\n"
                "- Değerlendirme: Çeşitli faktörler değerlendirildi.\n"
                "- Öneri: İleri adım olarak daha fazla veri toplanmalıdır.\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )
        raise NotImplementedError("Gerçek model entegrasyonu henüz eklenmedi")
