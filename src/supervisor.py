"""Süpervizör/router ajanı.

Kullanıcı mesajını analiz eder ve uygun uzman ajanıya yönlendirir.
Eğer mesaj belirsizse, kullanıcıdan açıklayıcı soru sorar.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from base_agent import BaseAgent


class SupervisorAgent(BaseAgent):
    """Kullanıcı isteğini analiz edip uygun ajana yönlendiren süpervizör."""

    system_prompt = """Sen bir süpervizör asistanısın.
Görevlerin:
- Kullanıcı mesajını analiz etmek
- Uygun uzman ajana (kod, araştırma, yazma, analiz) yönlendirmek
- Belirsiz isteklerde açıklayıcı soru sormak

Türkçe yanıt ver."""

    def __init__(self) -> None:
        super().__init__(provider="router", model="supervisor-v1", api_key="")

    # Anahtar kelime -> ajan adı eşleştirmeleri
    _ROUTE_KEYWORDS: Dict[str, str] = {
        "kod": "code",
        "program": "code",
        "fonksiyon": "code",
        "hata": "code",
        "debug": "code",
        "yazılım": "code",
        "araştır": "research",
        "bilgi": "research",
        "kaynak": "research",
        "araştırma": "research",
        "makale": "writer",
        "rapor": "writer",
        "e-posta": "writer",
        "yazı": "writer",
        "yazım": "writer",
        "analiz": "analyst",
        "veri": "analyst",
        "karşılaştır": "analyst",
        "raporla": "analyst",
    }

    def run(self, prompt: str, context: list) -> str:
        """Süpervizör olarak doğrudan yanıt üretir (genelde route() kullanılır)."""
        agent_name, reasoning = self.route(prompt, {})
        return f"{reasoning}\n\nSeçilen ajan: {agent_name}"

    def route(
        self,
        message: str,
        agents: Dict[str, BaseAgent],
    ) -> Tuple[str, str]:
        """Mesajı analiz edip uygun ajanı seçer.

        Returns:
            (agent_name, reasoning) veya ("clarify", açıklayıcı_soru)
        """
        if not message or not message.strip():
            return ("clarify", "Lütfen bir mesaj yazın. Size nasıl yardımcı olabilirim?")

        msg_lower = message.lower().strip()
        scores: Dict[str, int] = {}

        for keyword, agent_name in self._ROUTE_KEYWORDS.items():
            if keyword in msg_lower:
                scores[agent_name] = scores.get(agent_name, 0) + 1

        if not scores:
            return (
                "clarify",
                "Hangi konuda yardıma ihtiyacınız var? (kod yazma, araştırma, "
                "makale yazma veya veri analizi)",
            )

        # En yüksek puanı alan ajanı seç; eşitlikte ilk bulunan
        best_agent = max(scores, key=scores.get)
        reasoning = (
            f"Mesajınız '{best_agent}' ajanıyla ilgili görünüyor. "
            f"Bu istek için {best_agent} uzman ajanı yönlendirilecek."
        )

        # Eğer seçilen ajan kayıtlı değilse, kullanıcıya bildir
        if best_agent not in agents:
            reasoning += f"\n\nNot: '{best_agent}' ajanı şu anda kayıtlı değil."

        return (best_agent, reasoning)
