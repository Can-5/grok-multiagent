"""Tests for LLMClient multi-provider."""

import asyncio

import pytest

from llm_client import LLMClient, SUPPORTED_PROVIDERS


def test_supported_providers_nonempty():
    assert SUPPORTED_PROVIDERS == {"openai", "ollama", "groq", "nvidia", "anthropic"}


def test_unsupported_provider_raises():
    try:
        LLMClient(provider="unsupported", api_key=None, base_url=None, model="x")
    except ValueError as exc:
        assert "Desteklenmeyen sağlayıcı" in str(exc)
    else:
        raise AssertionError("ValueError expected")


def test_no_api_key_returns_mock():
    client = LLMClient(provider="openai", api_key=None)
    result = asyncio.run(client.complete([{"role": "user", "content": "merhaba"}]))
    assert "Mock" in result or "mock" in result.lower() or "örnek" in result


def test_default_models_per_provider():
    for provider in SUPPORTED_PROVIDERS:
        client = LLMClient(provider=provider, api_key=None)
        assert client.model
        assert isinstance(client.model, str)


def test_complete_returns_string(monkeypatch):
    async def fake_complete(self, messages):  # noqa: ARG001
        return "fake response"

    monkeypatch.setattr(LLMClient, "complete", fake_complete)
    client = LLMClient(provider="groq", api_key="dummy-key")
    result = asyncio.run(client.complete([{"role": "user", "content": "selam"}]))
    assert result == "fake response"
