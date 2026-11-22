"""Kod ajanı — yazılım geliştirme, hata ayıklama ve kod inceleme."""

from __future__ import annotations

from typing import List

from base_agent import BaseAgent


class CodeAgent(BaseAgent):
    """Kodlamayla ilgili görevleri yerine getiren uzman ajan."""

    system_prompt = """Sen bir uzman yazılım geliştirici asistanısın.
Görevlerin:
- Kullanıcıya temiz, okunabilir ve güvenli kod yazmak
- Hata ayıklama (debug) yapmak ve çözüm önermek
- Kod inceleme yapıp iyileştirme önerileri sunmak
- Programlama dilleri arasında dönüşüm yapmak

Türkçe yanıt ver. Kod bloklarını markdown ile biçimlendir."""

    def run(self, prompt: str, context: List[dict]) -> str:
        """Kodlama isteğini işler ve kod odaklı yanıt üretir."""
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
                f"[CodeAgent - mock] '{last_user}' isteği için kod önerisi:\n\n"
                "```python\n# Kodunuz burada oluşturulacak\nprint('Merhaba Dünya')\n```\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )
        # Gerçek model çağrısı buraya gelecek (OpenAI/Anthropic/Grok)
        raise NotImplementedError("Gerçek model enteşkasyonu henüz eklenmedi")
