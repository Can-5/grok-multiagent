"""Multi-provider LLM client for Grok-like multi-agent app.

Desteklenen sağlayıcılar: openai, ollama, groq, nvidia, anthropic.
Hepsi OpenAI-uyumlu HTTP arayüzü üzerinden (POST /chat/completions).
api_key yoksa mock yanıt döner, hata fırlatmaz.
"""

from __future__ import annotations

from typing import Any

import httpx

SUPPORTED_PROVIDERS = {"openai", "ollama", "groq", "nvidia", "anthropic"}


class LLMClient:
    """OpenAI-uyumlu HTTP arayüzüyle çok sağlayıcılı LLM istemcisi."""

    def __init__(
        self,
        provider: str,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self.provider = provider.lower()
        if self.provider not in SUPPORTED_PROVIDERS:
            raise ValueError("Desteklenmeyen sağlayıcı")
        self.api_key = api_key
        self.base_url = base_url
        self.model = model or self._default_model()

    def _default_model(self) -> str:
        defaults = {
            "openai": "gpt-4o-mini",
            "ollama": "llama3",
            "groq": "llama-3.1-8b-instant",
            "nvidia": "nvidia/nemotron-4",
            "anthropic": "claude-3-haiku-20240307",
        }
        return defaults[self.provider]

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if self.provider == "anthropic":
            headers["anthropic-version"] = "2023-06-01"
        return headers

    def _url(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/") + "/chat/completions"
        default_base = {
            "openai": "https://api.openai.com/v1",
            "ollama": "http://localhost:11434/v1",
            "groq": "https://api.groq.com/openai/v1",
            "nvidia": "https://integrate.api.nvidia.com/v1",
            "anthropic": "https://api.anthropic.com/v1",
        }
        return default_base[self.provider] + "/chat/completions"

    def _payload(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "stream": False,
        }

    async def complete(self, messages: list[dict[str, str]]) -> str:
        """Mesaj listesini modele iletir ve yanıt metnini döner.

        Yapılandırılmamışsa (api_key yok) mock yanıt döner, hata fırlatmaz.
        """
        if not self.api_key:
            return self._mock(messages)

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    self._url(), headers=self._headers(), json=self._payload(messages)
                )
            if resp.status_code in (401, 403):
                return "Hata: Geçersiz API anahtarı veya kimlik doğrulama hatası."
            if resp.status_code == 429:
                return "Hata: İstek sınırına ulaşıldı. Lütfen daha sonra tekrar deneyiniz."
            if resp.status_code >= 400:
                return f"Hata: Sunucu hatası ({resp.status_code})."
            data = resp.json()
            return data.get("choices", [{}])[0].get("message", {}).get("content", "")
        except httpx.ConnectError:
            return "Hata: Bağlantı hatası. İnternet bağlantınızı kontrol ediniz."
        except httpx.RequestError:
            return "Hata: Bağlantı hatası. Sunucuya ulaşılamıyor."
        except Exception:  # noqa: BLE001
            return "Hata: Model yanıtı işlenemedi."

    def _mock(self, messages: list[dict[str, str]]) -> str:
        last = messages[-1].get("content", "") if messages else ""
        return (
            f"[Mock yanıt - {self.provider}] '{last[:60]}...' mesajına göre örnek bir yanıt. "
            "Gerçek bir API anahtarı yapılandırıldığında seçilen sağlayıcıdan yanıt alınacaktır."
        )
