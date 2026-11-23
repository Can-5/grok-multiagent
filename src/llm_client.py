"""Tüm AI sağlayıcılarını destekleyen LLM istemcisi.

Desteklenen sağlayıcılar: openai, ollama, groq, nvidia, anthropic.
Tüm sağlayıcılar OpenAI-uyumlu /chat/completions arayüzünü kullanır;
anthropic için küçük bir adaptör vardır.
"""

from __future__ import annotations

from typing import Any

import httpx


class LLMClient:
    """Çok sağlayıcılı LLM istemcisi.

    Attributes:
        provider: Sağlayıcı adı (openai, ollama, groq, nvidia, anthropic)
        api_key: API anahtarı (isteğe bağlı)
        base_url: Özel base URL (isteğe bağlı, NVIDIA NIM için önerilir)
        model: Model adı
    """

    SUPPORTED_PROVIDERS = {"openai", "ollama", "groq", "nvidia", "anthropic", "router", "mock"}

    def __init__(
        self,
        provider: str,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "default",
    ) -> None:
        # Herhangi bir sağlayıcı adı kabul edilir; sınırlama yoktur.
        # Kullanıcı kendi sağlayıcısını (örn. kendi NVIDIA NIM endpoint'i) belirtebilir.
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    def _build_url(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/") + "/chat/completions"

        defaults: dict[str, str] = {
            "openai": "https://api.openai.com/v1/chat/completions",
            "ollama": "http://localhost:11434/v1/chat/completions",
            "groq": "https://api.groq.com/openai/v1/chat/completions",
            "nvidia": "https://integrate.api.nvidia.com/v1/chat/completions",
            "anthropic": "https://api.anthropic.com/v1/messages",
        }
        return defaults.get(self.provider, defaults["openai"])

    def _build_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.provider == "anthropic":
            headers["x-api-key"] = self.api_key or ""
            headers["anthropic-version"] = "2023-06-01"
        elif self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _build_payload(self, messages: list[dict]) -> dict[str, Any]:
        if self.provider == "anthropic":
            system = ""
            user_messages: list[dict] = []
            for m in messages:
                if m.get("role") == "system":
                    system = m.get("content", "")
                else:
                    user_messages.append(m)
            return {
                "model": self.model,
                "system": system,
                "messages": user_messages,
                "max_tokens": 1000,
            }
        return {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
        }

    async def complete(self, messages: list[dict]) -> str:
        """Mesaj listesini sağlayıcıya gönderir ve yanıt metnini döner."""
        url = self._build_url()
        headers = self._build_headers()
        payload = self._build_payload(messages)

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data: dict[str, Any] = resp.json()

                if self.provider == "anthropic":
                    content = data.get("content", [])
                    if content and isinstance(content, list):
                        return str(content[0].get("text", ""))
                    return ""

                choices = data.get("choices", [])
                if choices and isinstance(choices, list):
                    message = choices[0].get("message", {})
                    if isinstance(message, dict):
                        return str(message.get("content", ""))
                return ""
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status == 401:
                    return "Hata: Geçersiz API anahtarı."
                if status == 429:
                    return "Hata: Çok fazla istek. Lütfen daha sonra tekrar deneyin."
                return f"Hata: Sunucu hatası ({status})."
            except httpx.RequestError:
                return "Hata: AI servisine bağlanılamadı."
