"""Yazar ajanı — makale, rapor, e-posta ve içerik üretimi."""

from __future__ import annotations

from typing import List

from base_agent import BaseAgent


class WriterAgent(BaseAgent):
    """Yazım ve içerik üretim görevlerini yerine getiren uzman ajan."""

    system_prompt = """Sen bir uzman yazar ve editör asistanısın.
Görevlerin:
- Makale, rapor, e-posta ve diğer yazılı içerikler üretmek
- Metinleri düzenlemek, düzeltmek ve iyileştirmek
- Farklı tonlarda (resmi, samimi, eğlenceli) yazı yazmak
- Özetleme veparafrase yapmak

Türkçe yanıt ver. Yazı akıcı ve düzenli olmalı."""

    def run(self, prompt: str, context: List[dict]) -> str:
        """Yazma isteğini işler ve içerik odaklı yanıt üretir."""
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
                f"[WriterAgent - mock] '{last_user}' konusunda içerik önerisi:\n\n"
                "Başlık: Bu konuda kapsamlı bir inceleme\n\n"
                "Giriş: Bu makalede konunun temel yönleri ele alınacaktır.\n\n"
                "Sonuç: Konunun önemi ve geleceği hakkında değerlendirme.\n\n"
                "Gerçek AI modeli bağlantısı için API anahtarı yapılandırın."
            )
        raise NotImplementedError("Gerçek model entegrasyonu henüz eklenmedi")
