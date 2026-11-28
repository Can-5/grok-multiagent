# Gerçek AI Model Entegrasyonu (Tüm Sağlayıcılar) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mock yanıtlardan çıkarak, OpenAI / Ollama / Groq / NVIDIA NIM / Anthropic gibi tüm sağlayıcıları destekleyen gerçek bir LLMClient entegre etmek.

**Architecture:** Tek bir `LLMClient` sınıfı (`src/llm_client.py`) tüm sağlayıcıları OpenAI-uyumlu HTTP arayüzüyle destekler. `BaseAgent._call_model()` bu istemciyi çağırır; sağlayıcı yoksa veya yapılandırılmamışsa mock yanıt döner. FastAPI `/chat` ve `/agents/custom` endpoint'leri sağlayıcı/model/api_key bilgisini ajana iletir.

**Tech Stack:** Python 3.11+, FastAPI, httpx, pydantic, pytest

**Spec:** docs/superpowers/specs/ (design doc from brainstorming); no separate spec file for this feature — plan carries the decisions.

## Global Constraints

- Tüm metin ve hata mesajları Türkçe olmalı.
- Mock desteklenmeye devam eder (api_key yoksa mock yanıt).
- `LLMClient.complete()` async olmalı (httpx.AsyncClient).
- Desteklenen sağlayıcılar: openai, ollama, groq, nvidia, anthropic.
- NVIDIA NIM OpenAI-uyumlu arayüz kullanır (base_url üzerinden yapılandırılabilir).
- Mevcut testlerin hepsi (43 adet) geçmeye devam etmelidir.

## Review Focus

1. Geçersiz sağlayıcı adı girildiğinde: `ValueError` beklenir.
2. API anahtarı eksikse: mock yanıt dönmeli, hata fırlatmamalı.
3. HTTP 401/403 (geçersiz API anahtarı): Türkçe hata mesajı döner.
4. HTTP 429 (rate limit): yeniden deneme veya Türkçe hata mesajı beklenir.
5. Ağ bağlantısı yoksa: "Bağlantı hatası" Türkçe mesajı dönmeli.

---

### Task 1: Create LLMClient with all provider support

**Files:**
- Create: `src/llm_client.py`
- Test: `tests/test_llm_client.py`

**Interfaces:**
- Consumes: none
- Produces: `class LLMClient(provider: str, api_key: str | None, base_url: str | None, model: str)` with `async def complete(messages: list[dict]) -> str`

- [ ] **Step 1: Write the failing test**

```python
def test_llm_client_unsupported_provider_raises():
    import pytest
    from llm_client import LLMClient
    with pytest.raises(ValueError, match="Desteklenmeyen sağlayıcı"):
        LLMClient(provider="unsupported", api_key=None, base_url=None, model="x")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_llm_client.py::test_llm_client_unsupported_provider_raises -v`
Expected: FAIL with "ModuleNotFoundError" or "class not defined"

- [ ] **Step 3: Implement `LLMClient` in `src/llm_client.py`**

`__init__` validates provider in {openai, ollama, groq, nvidia, anthropic}; `complete()` builds provider-specific headers/URL and calls httpx POST; returns response text.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_llm_client.py::test_llm_client_unsupported_provider_raises -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/llm_client.py tests/test_llm_client.py
git commit -m "feat: add LLMClient with multi-provider support"
```

---

### Task 2: Integrate LLMClient into BaseAgent._call_model

**Files:**
- Modify: `src/base_agent.py`
- Test: `tests/test_base_agent.py` (add test for configured agent calling real model)

**Interfaces:**
- Consumes: `LLMClient` from `src/llm_client.py`
- Produces: `BaseAgent._call_model(context)` calls `self.llm_client.complete(context)` when configured

- [ ] **Step 1: Write the failing test**

```python
def test_base_agent_call_model_uses_llm_client():
    # Agent configured with real api_key should call LLMClient, not mock
    ...
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_base_agent.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `_call_model` in `src/base_agent.py`**

Store `self.llm_client = LLMClient(provider, api_key, base_url, model)` in `__init__`; `_call_model` calls `asyncio.run(self.llm_client.complete(context))` if `is_configured()`, else returns mock.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_base_agent.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/base_agent.py tests/test_base_agent.py
git commit -m "feat: wire LLMClient into BaseAgent._call_model"
```

---

### Task 3: Remove NotImplementedError from specialist agents

**Files:**
- Modify: `src/agents/code_agent.py`, `src/agents/research_agent.py`, `src/agents/writer_agent.py`, `src/agents/analyst_agent.py`

**Interfaces:**
- Consumes: `BaseAgent._call_model()` (already wired)
- Produces: specialist agents' `_call_model` delegates to `super()._call_model(context)` instead of raising NotImplementedError

- [ ] **Step 1: Write the failing test**

```python
def test_code_agent_real_model_call():
    agent = CodeAgent(provider="openai", model="gpt-4", api_key="sk-test")
    assert agent.is_configured()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/ -k "agent" -v`
Expected: PASS already (agents exist), but run to confirm

- [ ] **Step 3: Modify specialist agents**

Replace `raise NotImplementedError(...)` with `return super()._call_model(context)` in each agent's `_call_model`.

- [ ] **Step 4: Run all existing tests**

Run: `pytest tests/ -v`
Expected: 43+ tests PASS

- [ ] **Step 5: Commit**

```bash
git add src/agents/code_agent.py src/agents/research_agent.py src/agents/writer_agent.py src/agents/analyst_agent.py
git commit -m "feat: specialist agents delegate to real LLM client"
```

---

### Task 4: Update FastAPI endpoints for provider config

**Files:**
- Modify: `src/main.py`
- Test: `tests/test_e2e.py` (extend existing)

**Interfaces:**
- Consumes: `ChatRequest` extended with optional `provider`, `model`, `api_key`
- Produces: `/chat` passes provider config to agent; `/agents/custom` passes through to factory

- [ ] **Step 1: Write the failing test**

```python
def test_chat_with_provider_config():
    POST /chat with {"message": "merhaba", "agent_name": "code", "provider": "openai", "model": "gpt-4", "api_key": "sk-test"}
    expect 200 and agent_used == "code"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_e2e.py -v`
Expected: FAIL (endpoint doesn't accept provider fields yet)

- [ ] **Step 3: Implement endpoint changes in `src/main.py`**

Add `provider`, `model`, `api_key` optional fields to `ChatRequest`; when creating/calling agent, pass these to construct LLMClient-backed agent instance.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_e2e.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_e2e.py
git commit -m "feat: pass provider config through /chat endpoint"
```

---

### Task 5: Full test suite and end-to-end verification

**Files:**
- Test: `tests/test_llm_client_integration.py` (optional, httpx mock)

**Interfaces:**
- Consumes: all previous tasks
- Produces: all tests pass, curl verification of /chat with real provider config

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/ -v`
Expected: all tests PASS

- [ ] **Step 2: Start backend and curl /chat with provider config**

Run: `python src/main.py &` then `curl -X POST http://127.0.0.1:8000/chat ...`
Expected: 200 OK with real provider attempt

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "feat: complete real AI model integration with all providers"
```
