# Grok-like Multi-Agent AI Desktop App — Full Build (Özellik 1–5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Diskte yok olan Grok-taklit masaüstü AI uygulamasının tamamını (Tauri v2 Rust kabuk + FastAPI Python arka uç + vanilla HTML/JS/CSS arayüz) ve tüm özellikleri (1: tüm sağlayıcılarla gerçek AI model entegrasyonu, 2: sohbet geçmişi, 3: dosya yükleme/analiz, 4: ayrı agent pencereleri, 5: NVIDIA yerel model) sıfırdan kurmak.

**Architecture:** Tek Python FastAPI arka ucu tüm endpointleri sunar (`/agents`, `/chat`, `/agents/custom`, `/chat/history`, `/upload`, `/agents/windows`). `LLMClient` (openai/ollama/groq/nvidia/anthropic, OpenAI-uyumlu HTTP) `BaseAgent._call_model`'i besler; yapılandırılmayansa mock yanıt. Tauri v2 Rust ana pencere + IPC üzerinden `send_message`, `list_agents`, `open_agent_window` komutlarını açar. Vanilla JS arayüz sohbeti, geçmişi, dosya yüklemeyi ve agent-pencere yönetimini üstlenir. Tüm metin/hata Türkçe.

**Tech Stack:** Python 3.11+ (FastAPI, httpx, pydantic, pytest), Tauri v2 (Rust, cargo-tauri), vanilla HTML/JS/CSS.

**Spec:** Bu plan kaynak-spezifikasyon 역할을 üstlenir; ayrı tasarım dosyası yok. Komutlar/endpointler Türkçe hata mesajı döner.

---

## Global Constraints

- Tüm metin ve hata mesajları Türkçe olmalı.
- Mock desteklenmeye devam eder (api_key yoksa mock yanıt, hata fırlatılmaz).
- `LLMClient.complete()` async (httpx.AsyncClient).
- Desteklenen sağlayıcılar: openai, ollama, groq, nvidia, anthropic. NVIDIA NIM OpenAI-uyumlu arayüz (base_url üzerinden yapılandırılır).
- Geçersiz sağlayıcı adı -> `ValueError` ("Desteklenmeyen sağlayıcı").
- API anahtarı eksikse -> mock yanıt (hata yok).
- HTTP 401/403 -> Türkçe hata. HTTP 429 -> Türkçe hata / yeniden deneme. Ağ yok -> "Bağlantı hatası".
- Sohbet geçmişi JSON dosyasıyla kalıcı (`data/chat_history.json`).
- Dosya yükleme `data/uploads/` klasörüne kaydedilir; metin/PDF/image çıkarıp analiz edilir.
- Ayrı agent penceresi Tauri `WebviewWindow` ile açılır; her biri kendi sohbetini yönetir.
- Varsayılan 5 agent: code, research, writer, analyst, supervisor.

## Review Focus (özelliklerin ihtimalle sıkıştırılan/test edilmemiş kenar durumları)

1. Boş mesaj gönderildiğinde -> 400 Türkçe hata, sohbet kaydedilmez.
2. Bilinmeyen agent adı ile `/chat` -> 400/404 Türkçe hata.
3. Geçersiz dosya türü / çok büyük dosya yükleme -> Türkçe hata, dosya kaydedilmez.
4. Geçmişteki bir sohbete devam etmek (load) -> mevcut mesajlar geri yüklenir, yeni mesaj eklenir.
5. Agent penceresi açılırken mevcut sohbet geçmişi yeni pencerede taşınmaz (yeni pencerede boş başlar, geçmiş sidebar'dan seçilebilir).
6. NVIDIA sağlayıcısı seçildi ama base_url/model eksikse -> mock yanıt, hata yok.

---

### Task 1: Proje yapısı, Tauri kabuğu ve FastAPI arka uç scaffolding

**Files:**
- Create: `src/main.py` (FastAPI app, `/agents`, `/chat`, `/agents/custom` stub endpoints)
- Create: `src/base_agent.py` (BaseAgent: run, is_configured, mock _call_model)
- Create: `src/agent_registry.py` (AgentRegistry)
- Create: `src/supervisor.py` (SupervisorAgent keyword routing)
- Create: `src/custom_agent.py` (CustomAgent)
- Create: `src/agent_factory.py` (AgentFactory.create validation)
- Create: `src/agents/code_agent.py`, `research_agent.py`, `writer_agent.py`, `analyst_agent.py`
- Create: `src-tauri/Cargo.toml`, `src-tauri/build.rs`, `src-tauri/src/main.rs` (IPC: send_message, list_agents)
- Create: `src-tauri/tauri.conf.json` (Tauri v2)
- Create: `frontend/{index.html,app.js,style.css}` (chat UI, agent selector)
- Create: `requirements.txt` (fastapi, uvicorn, httpx, pydantic)
- Test: `tests/test_scaffold.py`

**Interfaces:**
- Consumes: none
- Produces: import edilebilir modüller; `/agents` -> 5 agent; `/chat` boş mesaj -> 400

- [ ] **Step 1: Write the failing test** — `tests/test_scaffold.py` import + `/agents` count assertions
- [ ] **Step 2: Run test to verify it fails** — `pytest tests/test_scaffold.py -v` (ModuleNotFoundError)
- [ ] **Step 3: Implement scaffolding** — tüm dosyaları oluştur, varsayılan agentleri kaydet, Tauri IPC komutlarını ekle
- [ ] **Step 4: Run test to verify it passes** — `pytest tests/test_scaffold.py -v` PASS
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: project scaffolding, Tauri shell, FastAPI backend"`

---

### Task 2: LLMClient multi-provider + BaseAgent entegrasyonu (Özellik 1 & 5)

**Files:**
- Create: `src/llm_client.py` (LLMClient: openai/ollama/groq/nvidia/anthropic, async complete)
- Create: `tests/test_llm_client.py`
- Modify: `src/base_agent.py` (_call_model LLMClient ile, mock fallback)
- Modify: 4 specialist agents (_call_model -> super()._call_model)

**Interfaces:**
- Consumes: none
- Produces: `LLMClient(provider, api_key, base_url, model).complete(messages) -> str`; `BaseAgent._call_model(context) -> str`

- [ ] **Step 1: Write failing test** — `test_llm_client_unsupported_provider_raises`, mock-fallback test
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement LLMClient** — provider bazlı headers/URL, httpx.POST, 401/403/429/ağ hata Türkçe mesajı
- [ ] **Step 4: Wire BaseAgent** — `self.llm_client`, is_configured() kontrolü, mock döndür
- [ ] **Step 5: Specialist agents delegate to super()**
- [ ] **Step 6: Run full test suite** — PASS
- [ ] **Step 7: Commit**

---

### Task 3: Sohbet geçmişi kaydet/yükle (Özellik 2)

**Files:**
- Create: `src/chat_history.py` (ChatHistory: save_session, load_session, list_sessions, append_message; JSON)
- Modify: `src/main.py` (`/chat/history`, `/chat/history/{session_id}`, `/chat/sessions` endpointleri; `/chat` mesajı kaydeder)
- Modify: `frontend/app.js` + `index.html` (geçmiş sidebar, oturum seçici, geçmiş yükle)
- Test: `tests/test_chat_history.py`, `tests/test_e2e.py` genişlet

**Interfaces:**
- Consumes: none
- Produces: `ChatHistory.save(session_id, messages) -> None`; `load(session_id) -> list`; `list() -> list`

- [ ] **Step 1: Write failing test** — save/load/list round-trip, dosya oluşturulur
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement ChatHistory** — JSON atomik yazma, klasör oluşturma
- [ ] **Step 4: Expose endpoints** — `/chat/history` POST/GET, `/chat/sessions` GET
- [ ] **Step 5: Frontend geçmiş UI** — sidebar, oturum seçici, geçmiş yükleme
- [ ] **Step 6: Run tests** — PASS
- [ ] **Step 7: Commit**

---

### Task 4: Dosya yükleme & analiz (Özellik 3)

**Files:**
- Create: `src/file_upload.py` (UploadManager: save_file, extract_text, analyze; desteklenen türler: .txt/.md/.py/.pdf/.png/.jpg)
- Modify: `src/main.py` (`/upload` POST, dosya analizi sonucu döner; `/chat` dosya ek ile)
- Modify: `frontend/{index.html,app.js,style.css}` (dosya seçici, yükleme butonu, analiz sonucu görünümü)
- Test: `tests/test_file_upload.py`, `tests/test_e2e.py` genişlet

**Interfaces:**
- Consumes: none
- Produces: `UploadManager.save(file_bytes, filename) -> path`; `extract_text(path) -> str`; `analyze(text) -> str` (özet)

- [ ] **Step 1: Write failing test** — dosya kaydı, metin çıkarma, analiz özeti, geçersiz tür reddedilir
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement UploadManager** — klasör oluşturma, tür filtreleme, metin çıkarma (basit), analiz (LLMClient veya kısaltma özeti)
- [ ] **Step 4: Expose `/upload` endpoint** — multipart, analiz sonucu döner
- [ ] **Step 5: Frontend dosya UI** — input, yükleme, analiz sonucu kutusu
- [ ] **Step 6: Run tests** — PASS
- [ ] **Step 7: Commit**

---

### Task 5: Ayrı agent pencereleri (Özellik 4, Tauri)

**Files:**
- Modify: `src-tauri/src/main.rs` (`open_agent_window` IPC komutu; WebviewWindow per agent)
- Modify: `src/main.py` (`/agents/windows` endpoint veya window açma sinyali)
- Modify: `frontend/app.js` + `index.html` ("Yeni pencerede aç" butonu, agent seçimiyle pencere açma)
- Test: `tests/test_e2e.py` (Tauri window komutu mocked veya basit assertion)

**Interfaces:**
- Consumes: none
- Produces: Tauri `open_agent_window(agent_name)` -> yeni WebviewWindow açar

- [ ] **Step 1: Write failing test** — window açma komutu çağrılır
- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement Tauri window IPC** — `tauri::WebviewWindowBuilder`, label per agent
- [ ] **Step 4: Frontend "yeni pencerede aç"** — `invoke('open_agent_window', {agentName})`
- [ ] **Step 5: Run tests / cargo check** — PASS
- [ ] **Step 6: Commit**

---

### Task 6: Tam test paketi, E2E doğrulama ve build (Özellik 5 NVIDIA dahil; hepsi)

**Files:**
- Test: `tests/test_e2e.py` (tüm endpointler, geçmiş, dosya, window)
- Modify: `src-tauri/tauri.conf.json` (build ayarları)
- Create: `README.md` (kurulum, çalıştırma, özellikler)

**Interfaces:**
- Consumes: tüm önceki tasklar
- Produces: `pytest tests/ -v` hepsi PASS; `cargo tauri build` paketler üretir

- [ ] **Step 1: Write/extend E2E tests** — tüm akışları kapsar
- [ ] **Step 2: Run full test suite** — PASS
- [ ] **Step 3: cargo tauri build** — deb/rpm/AppImage (veya en azından başarılı derleme)
- [ ] **Step 4: curl doğrulama** — `/agents`, `/chat`, `/chat/history`, `/upload`
- [ ] **Step 5: Commit** — `git add -A && git commit -m "feat: complete multi-agent app with all features"`

---

## Not

Özellik 5 (NVIDIA yerel model) zaten Özellik 1'deki `nvidia` sağlayıcısı (OpenAI-uyumlu base_url) ile kapsanmıştır; ayrı bir kod değişikliği gerektirmez, yalnızca yapılandırma ve testle doğrulanır.

Kullanıcı "onay almadan yap" / "hepsini yap" dediği için bu plan doğrudan Native yürütülür; ayrı onay beklenmez.
