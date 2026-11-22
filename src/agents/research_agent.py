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
        """Gerçek AI modeli çağrısını yapar; yoksa mock yanıt döndürür."""
        if not self.api_key or self.api_key == "test-key":
            last_user = next(
                (m["content"] for m in reversed(context) if m.get("role") == "user"),
                "",
            )
            return (
                f"[ResearchAgent - mock] '{last_user}' konusu hakkında araştırma:\n\n"
                "- Özet: Bu konu hakkında kapsamlı bilgi toplanmalıdır.\n"
                "- Ana bulgular: Kaynak x, y ve z incelenmelidir.\n"
                "- Öneri: Güncel referanslardan yararlanın.\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )
        raise NotImplementedError("Gerçek model entegrasyonu henüz eklenmedi")
