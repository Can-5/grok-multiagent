"""Supervisor agent: keyword-based routing to specialists."""

from __future__ import annotations

from typing import Any

from base_agent import BaseAgent


class SupervisorAgent(BaseAgent):
    ROUTES = {
        "code": ["kod", "code", "program", "python", "javascript", "hata", "debug", "fonksiyon", "sınıf", "class"],
        "research": ["araştır", "research", "web", "internet", "bilgi", "makale", "kaynak", "ara"],
        "writer": ["yaz", "writer", "makale", "hikaye", "eposta", "email", "metin", "özetle"],
        "analyst": ["analiz", "analyst", "veri", "data", "istatistik", "rapor", "yorumla"],
    }

    def __init__(self, name: str = "supervisor", **kwargs: Any) -> None:
        system_prompt = kwargs.pop(
            "system_prompt",
            "Sen bir süpervizör agentsin. Kullanıcının isteğini inceleyip, en uygun "
            "uzman ajenaya (code, research, writer, analyst) yönlendir. Eğer hangi "
            "ajenanın uygun olduğu net değilse veya genel bir soruysa 'clarify' dön.",
        )
        super().__init__(
            name=name, role="supervisor", system_prompt=system_prompt, **kwargs
        )

    def route(self, message: str) -> str:
        lowered = message.lower()
        scores: dict[str, int] = {agent: 0 for agent in self.ROUTES}
        for agent, keywords in self.ROUTES.items():
            for kw in keywords:
                if kw in lowered:
                    scores[agent] += 1
        best = max(scores, key=scores.get)  # type: ignore[arg-type]
        if scores[best] == 0:
            return "clarify"
        return best

    def _call_model(self, context: list[dict[str, str]]) -> str:
        user_msg = context[-1].get("content", "") if context else ""
        target = self.route(user_msg)
        if target == "clarify":
            return (
                "İsteğiniz hangi konuyla ilgili olduğunu netleştirebilir misiniz? "
                "Kod yazma, araştırma, yazım veya analiz konularında yardımcı olabilirim."
            )
        return f"[Yönlendirme: {target}] İsteğiniz {target} uzman ajenasına iletildi."
