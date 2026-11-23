"""LLMClient tests — provider validation and error handling."""

from llm_client import LLMClient


def test_llm_client_any_provider_accepted():
    """Herhangi bir sağlayıcı adı kabul edilir (kullanıcı kendi NVIDIA NIM endpoint'ini tanımlayabilir)."""
    client = LLMClient(provider="any-provider", api_key="key-123", model="my-model")
    assert client.provider == "any-provider"


def test_llm_client_supported_providers():
    for provider in ("openai", "ollama", "groq", "nvidia", "anthropic"):
        client = LLMClient(provider=provider, api_key="test-key", model="test-model")
        assert client.provider == provider
        assert client.model == "test-model"


def test_llm_client_build_url_defaults():
    client = LLMClient(provider="openai", api_key="sk-test", model="gpt-4")
    assert client._build_url() == "https://api.openai.com/v1/chat/completions"

    client = LLMClient(provider="groq", api_key="test-key", model="mixtral")
    assert client._build_url() == "https://api.groq.com/openai/v1/chat/completions"

    client = LLMClient(provider="nvidia", api_key="test-key", model="nemotron")
    assert client._build_url() == "https://integrate.api.nvidia.com/v1/chat/completions"

    client = LLMClient(provider="ollama", api_key=None, model="llama3")
    assert client._build_url() == "http://localhost:11434/v1/chat/completions"


def test_llm_client_build_url_custom_base():
    client = LLMClient(
        provider="nvidia",
        api_key="test-key",
        base_url="https://my-nim.endpoint/v1",
        model="nemotron",
    )
    assert client._build_url() == "https://my-nim.endpoint/v1/chat/completions"


def test_llm_client_build_headers_openai():
    client = LLMClient(provider="openai", api_key="sk-123", model="gpt-4")
    headers = client._build_headers()
    assert headers["Authorization"] == "Bearer sk-123"
    assert headers["Content-Type"] == "application/json"


def test_llm_client_build_headers_anthropic():
    client = LLMClient(provider="anthropic", api_key="sk-ant-123", model="claude-3")
    headers = client._build_headers()
    assert headers["x-api-key"] == "sk-ant-123"
    assert headers["anthropic-version"] == "2023-06-01"
    assert "Authorization" not in headers


def test_llm_client_build_payload_openai():
    client = LLMClient(provider="openai", api_key="sk-test", model="gpt-4")
    messages = [
        {"role": "system", "content": "Sen yardımcı bir asistanısın."},
        {"role": "user", "content": "Merhaba"},
    ]
    payload = client._build_payload(messages)
    assert payload["model"] == "gpt-4"
    assert payload["messages"] == messages
    assert payload["temperature"] == 0.7


def test_llm_client_build_payload_anthropic():
    client = LLMClient(provider="anthropic", api_key="sk-ant", model="claude-3")
    messages = [
        {"role": "system", "content": "Sen bir asistanısın."},
        {"role": "user", "content": "Merhaba"},
    ]
    payload = client._build_payload(messages)
    assert payload["model"] == "claude-3"
    assert payload["system"] == "Sen bir asistanısın."
    assert payload["messages"] == [{"role": "user", "content": "Merhaba"}]
    assert payload["max_tokens"] == 1000
