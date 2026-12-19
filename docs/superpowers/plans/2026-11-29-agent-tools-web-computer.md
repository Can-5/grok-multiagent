# Agent Tools: Web Access & Computer Control Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add web access (search + browser automation) and computer control (filesystem, shell, desktop automation) to agents via a secure Tool architecture with audit logging and approval gates.

**Architecture:** Introduce a `Tool` base class and `ToolRegistry` — each capability (web search, browser, file ops, shell, desktop) is a Tool. Agents receive a `ToolRegistry` reference and invoke tools via `await tool.execute(params)`. Tools declare `risk_level` (READ/WRITE/EXECUTE/DESTRUCTIVE); DESTRUCTIVE tools require frontend approval via Tauri IPC before execution. All invocations are logged to an `AuditLog` (SQLite). Existing `ResearchAgent` gets web tools; new `SystemAgent` gets computer tools. Supervisor routes to appropriate agent.

**Tech Stack:** Python: `playwright` (browser), `duckduckgo-go`/`httpx` (search), `pyautogui`/`pynput`/`xdotool` (desktop), `aiofiles` (async files), `sqlite3` (audit log). Tauri v2: new IPC commands `tool_request_approval`, `tool_get_audit_log`. Frontend: approval modal, audit log viewer.

**Spec:** This plan implements the design agreed in conversation @299-@300.

## Global Constraints

- Python 3.11+, async/await throughout
- All new code typed with type hints, mypy strict compatible
- Turkish language for all user-facing strings (errors, UI, logs)
- Tauri v2 IPC patterns: `invoke()` from frontend, `#[tauri::command]` in Rust
- Playwright browsers installed via `playwright install chromium` (CI/system deps)
- Linux desktop automation requires: `xdotool`, `wmctrl`, `maim`/`scrot`, `xclip`/`wl-copy` (document as system deps)
- Audit log: SQLite at `~/.local/share/grok-multiagent/audit.db`
- No breaking changes to existing agent APIs — tools are additive

## Review Focus

1. **Tool execution without approval** — DESTRUCTIVE tools must never execute without explicit user approval; test: attempt shell `rm -rf /` → expect approval prompt, not execution
2. **Audit log completeness** — Every tool invocation (success/failure/denied) must be logged with timestamp, agent, tool, params hash, result hash, approval status; test: invoke 5 tools → verify 5 log entries
3. **Playwright resource leaks** — Browser/context/page must be closed on error/timeout; test: induce timeout → verify no orphan processes
4. **Desktop automation safety** — Mouse/keyboard actions must respect screen bounds, not interfere with other apps; test: move mouse to (9999,9999) → expect clamped or error
5. **Tool registry injection** — Agents must not instantiate tools directly; must receive `ToolRegistry` via constructor; test: create agent without registry → expect TypeError

---

### Task 1: Tool Infrastructure (Base Classes & Registry)

**Files:**
- Create: `src/tools/__init__.py`
- Create: `src/tools/base.py`
- Create: `src/tools/registry.py`
- Create: `src/tools/audit_log.py`
- Test: `tests/test_tools_base.py`

**Interfaces:**
- Consumes: (none — foundation)
- Produces:
  - `Tool` ABC: `name: str`, `description: str`, `risk_level: RiskLevel`, `requires_approval() -> bool`, `async execute(params: dict) -> ToolResult`, `async validate_params(params: dict) -> ValidationResult`
  - `ToolResult(success: bool, data: Any, error: str | None)`
  - `ToolRegistry.register(tool: Tool)`, `get(name: str) -> Tool`, `list() -> list[Tool]`
  - `AuditLog.log(entry: AuditEntry)`, `query(filter: AuditFilter) -> list[AuditEntry]`
  - `RiskLevel` enum: `READ`, `WRITE`, `EXECUTE`, `DESTRUCTIVE`

- [ ] **Step 1: Write failing tests** in `tests/test_tools_base.py`
  - `test_tool_abc_cannot_instantiate_directly`
  - `test_tool_risk_levels_enum`
  - `test_tool_registry_register_get_list`
  - `test_audit_log_write_and_query`
  - `test_tool_requires_approval_destructive_true_read_false`

- [ ] **Step 2: Run tests to verify they fail**
  Run: `cd /home/ilkaycan/Belgeler/Varsayılan\ Proje/grok-multiagent && python -m pytest tests/test_tools_base.py -v -p no:cacheprovider`
  Expected: FAIL (modules not exist)

- [ ] **Step 3: Implement `src/tools/base.py`**
  - `RiskLevel` enum (READ/WRITE/EXECUTE/DESTRUCTIVE)
  - `ToolResult` dataclass
  - `ValidationResult` dataclass
  - `Tool` ABC with abstract methods: `name`, `description`, `risk_level`, `execute`, `validate_params`
  - `Tool.requires_approval()` returns `self.risk_level == RiskLevel.DESTRUCTIVE`

- [ ] **Step 4: Implement `src/tools/registry.py`**
  - `ToolRegistry` class with dict storage
  - `register(tool)`, `get(name)`, `list()`, `has(name)`
  - Duplicate name raises `ValueError`

- [ ] **Step 5: Implement `src/tools/audit_log.py`**
  - `AuditEntry` dataclass: `id`, `timestamp`, `agent_name`, `tool_name`, `params_hash`, `result_hash`, `success`, `approved`, `duration_ms`, `error`
  - `AuditLog` class: SQLite at `~/.local/share/grok-multiagent/audit.db`
  - `init_db()` creates table with indexes on `timestamp`, `agent_name`, `tool_name`
  - `log(entry)`, `query(agent_name=None, tool_name=None, since=None, limit=100)`

- [ ] **Step 6: Run tests to verify they pass**
  Run: `python -m pytest tests/test_tools_base.py -v -p no:cacheprovider`
  Expected: PASS

- [ ] **Step 7: Commit**
  ```bash
  git add src/tools/ tests/test_tools_base.py
  git commit -m "feat(tools): base Tool ABC, ToolRegistry, AuditLog with SQLite"
  ```

---

### Task 2: Web Search Tool

**Files:**
- Create: `src/tools/web_search.py`
- Test: `tests/test_tools_web_search.py`

**Interfaces:**
- Consumes: `Tool`, `ToolResult`, `RiskLevel` from Task 1
- Produces: `WebSearchTool` class

- [ ] **Step 1: Write failing tests** in `tests/test_tools_web_search.py`
  - `test_web_search_tool_name_description`
  - `test_web_search_risk_level_read`
  - `test_web_search_validate_params_requires_query`
  - `test_web_search_execute_returns_results` (mock HTTP)
  - `test_web_search_execute_handles_network_error`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/tools/web_search.py`**
  - `WebSearchTool` extends `Tool`
  - `name = "web_search"`, `description = "Web arama yapar ve sonuçları döner"`, `risk_level = RiskLevel.READ`
  - `validate_params`: requires `query: str`, optional `max_results: int=10`
  - `execute`: uses `httpx` + DuckDuckGo HTML scraping OR `duckduckgo-go` library
  - Returns `ToolResult(data=[{"title", "url", "snippet"}])`
  - Turkish error messages for network/parsing failures

- [ ] **Step 4: Run tests to verify they pass**

- [ ] **Step 5: Commit**
  ```bash
  git add src/tools/web_search.py tests/test_tools_web_search.py
  git commit -m "feat(tools): WebSearchTool with DuckDuckGo scraping"
  ```

---

### Task 3: Browser Automation Tool (Playwright)

**Files:**
- Create: `src/tools/browser.py`
- Test: `tests/test_tools_browser.py`

**Interfaces:**
- Consumes: `Tool`, `ToolResult`, `RiskLevel` from Task 1
- Produces: `BrowserTool` class

- [ ] **Step 1: Write failing tests** in `tests/test_tools_browser.py`
  - `test_browser_tool_name_description`
  - `test_browser_risk_level_execute`
  - `test_browser_validate_params_requires_action`
  - `test_browser_execute_navigate_screenshot` (mock Playwright)
  - `test_browser_execute_click_type` (mock)
  - `test_browser_cleanup_on_error`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/tools/browser.py`**
  - `BrowserTool` extends `Tool`
  - `name = "browser"`, `description = "Tarayıcı otomasyonu: git, tıkla, yaz, screenshot al"`, `risk_level = RiskLevel.EXECUTE`
  - `validate_params`: requires `action: Literal["navigate", "click", "type", "screenshot", "wait", "eval"]`, params per action
  - Manages persistent Playwright `browser` + `context` (headless configurable)
  - `execute`: routes to action handler, returns `ToolResult(data={...})` with screenshot base64 if requested
  - `async close()` for cleanup — register with `atexit` or agent shutdown
  - Turkish errors for selector not found, timeout, navigation error

- [ ] **Step 4: Run tests to verify they pass** (may need `playwright install chromium` first)

- [ ] **Step 5: Commit**
  ```bash
  git add src/tools/browser.py tests/test_tools_browser.py
  git commit -m "feat(tools): BrowserTool with Playwright automation"
  ```

---

### Task 4: Filesystem Tool

**Files:**
- Create: `src/tools/filesystem.py`
- Test: `tests/test_tools_filesystem.py`

**Interfaces:**
- Consumes: `Tool`, `ToolResult`, `RiskLevel` from Task 1
- Produces: `FilesystemTool` class

- [ ] **Step 1: Write failing tests** in `tests/test_tools_filesystem.py`
  - `test_fs_tool_name_description`
  - `test_fs_risk_levels_read_write_destructive`
  - `test_fs_validate_params_per_action`
  - `test_fs_execute_read_write_list` (temp dir)
  - `test_fs_execute_delete_requires_approval` (mock approval)
  - `test_fs_path_traversal_blocked`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/tools/filesystem.py`**
  - `FilesystemTool` extends `Tool`
  - `name = "filesystem"`, `description = "Dosya sistemi işlemleri: oku, yaz, listele, sil, taşı"`, `risk_level = RiskLevel.WRITE` (default), `DELETE` action → `DESTRUCTIVE`
  - `validate_params`: `action: Literal["read", "write", "list", "delete", "move", "copy", "mkdir", "exists"]`, path(s), content (write)
  - Security: resolve paths, block `..` traversal, restrict to allowed roots (configurable, default `~/`)
  - `execute`: uses `aiofiles` for async read/write, `shutil`/`os` for others
  - Returns `ToolResult(data={...})` with content, file list, or success status

- [ ] **Step 4: Run tests to verify they pass**

- [ ] **Step 5: Commit**
  ```bash
  git add src/tools/filesystem.py tests/test_tools_filesystem.py
  git commit -m "feat(tools): FilesystemTool with path safety"
  ```

---

### Task 5: Shell Command Tool

**Files:**
- Create: `src/tools/shell.py`
- Test: `tests/test_tools_shell.py`

**Interfaces:**
- Consumes: `Tool`, `ToolResult`, `RiskLevel` from Task 1
- Produces: `ShellTool` class

- [ ] **Step 1: Write failing tests** in `tests/test_tools_shell.py`
  - `test_shell_tool_name_description`
  - `test_shell_risk_level_execute_destructive`
  - `test_shell_validate_params_requires_command`
  - `test_shell_execute_simple_command` (e.g., `echo hello`)
  - `test_shell_execute_timeout`
  - `test_shell_execute_blocked_destructive_without_approval`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/tools/shell.py`**
  - `ShellTool` extends `Tool`
  - `name = "shell"`, `description = "Shell komutu çalıştırır"`, `risk_level = RiskLevel.EXECUTE` (default), commands matching `rm -rf`, `mkfs`, `dd`, `shutdown`, `reboot` → `DESTRUCTIVE`
  - `validate_params`: `command: str`, `timeout: int=30`, `cwd: str|None`
  - `execute`: `asyncio.create_subprocess_shell` with stdout/stderr capture, timeout enforcement
  - Returns `ToolResult(data={"stdout": "", "stderr": "", "returncode": 0, "truncated": bool})`
  - Turkish errors for timeout, permission denied, command not found

- [ ] **Step 4: Run tests to verify they pass**

- [ ] **Step 5: Commit**
  ```bash
  git add src/tools/shell.py tests/test_tools_shell.py
  git commit -m "feat(tools): ShellTool with destructive command detection"
  ```

---

### Task 6: Desktop Automation Tool

**Files:**
- Create: `src/tools/desktop.py`
- Test: `tests/test_tools_desktop.py`

**Interfaces:**
- Consumes: `Tool`, `ToolResult`, `RiskLevel` from Task 1
- Produces: `DesktopTool` class

- [ ] **Step 1: Write failing tests** in `tests/test_tools_desktop.py`
  - `test_desktop_tool_name_description`
  - `test_desktop_risk_level_execute_destructive`
  - `test_desktop_validate_params_per_action`
  - `test_desktop_execute_mouse_move_click` (mock xdotool)
  - `test_desktop_execute_keyboard_type` (mock)
  - `test_desktop_execute_screenshot` (mock maim)
  - `test_desktop_execute_clipboard_get_set` (mock xclip)
  - `test_desktop_bounds_checking`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/tools/desktop.py`**
  - `DesktopTool` extends `Tool`
  - `name = "desktop"`, `description = "Masaüstü otomasyonu: fare, klavye, screenshot, clipboard, pencere"`, `risk_level = RiskLevel.EXECUTE` (default), `action` in `["click", "drag", "type_hotkey"]` on root window → `DESTRUCTIVE`
  - `validate_params`: `action: Literal["mouse_move", "mouse_click", "mouse_drag", "keyboard_type", "keyboard_hotkey", "screenshot", "clipboard_get", "clipboard_set", "window_list", "window_focus"]`, params per action
  - Backend: `subprocess` calls to `xdotool`, `wmctrl`, `maim`/`scrot`, `xclip`/`wl-copy` (Wayland/X11 detection)
  - Screen bounds checking: clamp coordinates to active monitor
  - Returns `ToolResult(data={...})` with screenshot base64, clipboard text, window list

- [ ] **Step 4: Run tests to verify they pass** (requires xdotool, wmctrl, maim, xclip installed)

- [ ] **Step 5: Commit**
  ```bash
  git add src/tools/desktop.py tests/test_tools_desktop.py
  git commit -m "feat(tools): DesktopTool with xdotool/wmctrl/maim backend"
  ```

---

### Task 7: Wire Tools into Agents (ResearchAgent + New SystemAgent)

**Files:**
- Modify: `src/agents/research_agent.py`
- Create: `src/agents/system_agent.py`
- Modify: `src/agent_factory.py` (register SystemAgent)
- Test: `tests/test_agents_tools.py`

**Interfaces:**
- Consumes: `ToolRegistry`, `WebSearchTool`, `BrowserTool`, `FilesystemTool`, `ShellTool`, `DesktopTool`
- Produces: Updated `ResearchAgent`, new `SystemAgent`, factory registration

- [ ] **Step 1: Write failing tests** in `tests/test_agents_tools.py`
  - `test_research_agent_has_web_tools`
  - `test_system_agent_has_computer_tools`
  - `test_agent_tool_registry_injected`
  - `test_supervisor_routes_to_system_agent`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Modify `src/agents/research_agent.py`**
  - Add `tool_registry: ToolRegistry` parameter to `__init__`
  - In `run()`: use `web_search` for queries, `browser` for deep research
  - Update system prompt to mention web/browser capabilities

- [ ] **Step 4: Create `src/agents/system_agent.py`**
  - `SystemAgent(BaseAgent)` with `tool_registry: ToolRegistry`
  - `role = "system"`, `system_prompt` = Turkish: dosya, shell, masaüstü yetenekleri
  - `run()`: parses user intent, selects appropriate tool(s), executes with approval handling

- [ ] **Step 5: Modify `src/agent_factory.py`**
  - Import `SystemAgent`, `ToolRegistry`, all tools
  - In `register_defaults()`: create `ToolRegistry`, register all 5 tools
  - Pass registry to `ResearchAgent` and `SystemAgent`
  - Register `SystemAgent` in `AgentRegistry`

- [ ] **Step 6: Run tests to verify they pass**

- [ ] **Step 7: Commit**
  ```bash
  git add src/agents/research_agent.py src/agents/system_agent.py src/agent_factory.py tests/test_agents_tools.py
  git commit -m "feat(agents): ResearchAgent web tools, SystemAgent computer tools"
  ```

---

### Task 8: Tauri IPC for Tool Approval & Audit Log

**Files:**
- Modify: `src-tauri/src/main.rs`
- Modify: `src-tauri/tauri.conf.json` (if new permissions needed)
- Test: (manual + integration via existing e2e)

**Interfaces:**
- Consumes: Existing Tauri setup, `AuditLog` query API
- Produces: New IPC commands

- [ ] **Step 1: Add IPC commands in `src-tauri/src/main.rs`**
  - `tool_request_approval(tool_name: String, action: String, params: serde_json::Value) -> bool` — shows native dialog, returns user choice
  - `tool_get_audit_log(limit: Option<u32>, agent: Option<String>, tool: Option<String>) -> Vec<AuditEntry>` — queries Python `AuditLog` via HTTP or direct SQLite
  - Add to `tauri::generate_handler!`

- [ ] **Step 2: Ensure Tauri permissions** — `dialog` feature already enabled, `fs` for audit DB path if needed

- [ ] **Step 3: Build and verify**
  Run: `cargo check` in `src-tauri/`
  Expected: PASS (0 warnings)

- [ ] **Step 4: Commit**
  ```bash
  git add src-tauri/src/main.rs
  git commit -m "feat(tauri): IPC for tool approval dialog and audit log query"
  ```

---

### Task 9: Frontend — Approval Modal & Audit Log Viewer

**Files:**
- Modify: `frontend/index.html`
- Modify: `frontend/app.js`
- Modify: `frontend/style.css`

**Interfaces:**
- Consumes: Tauri IPC `tool_request_approval`, `tool_get_audit_log`
- Produces: UI components

- [ ] **Step 1: Add approval modal in `frontend/index.html`**
  - Hidden `<dialog id="tool-approval-modal">` with tool name, action, params preview, "İzin Ver" / "Reddet" buttons
  - `data-tool-name`, `data-action`, `data-params` attributes for JS

- [ ] **Step 2: Add audit log panel in `frontend/index.html`**
  - Sidebar tab "Denetim Kayıtları" with table: Zaman, Agent, Tool, İşlem, Durum, Süre
  - "Yenile" button, filtre dropdown

- [ ] **Step 3: Implement JS in `frontend/app.js`**
  - `window.toolApprovalHandler = { pending: null, resolve: null }`
  - `invoke('tool_request_approval', ...)` shows modal, returns Promise<boolean>
  - Backend calls this via custom protocol? **Better:** Backend HTTP endpoint `/tools/approval` that frontend polls, or WebSocket. **Simpler:** Tool execution in Python calls a callback that uses `httpx` to POST to a local endpoint that Tauri serves? **Cleanest:** Python backend exposes `/tool/approval-request` POST, frontend polls `/tool/approval-pending` via `setInterval`, shows modal, POSTs response to `/tool/approval-response`. But this adds complexity.
  - **Alternative (chosen):** Tool execution is initiated from frontend. Frontend calls `invoke('tool_request_approval')` → shows modal → returns boolean → frontend calls `/chat` with `approved_tool=true`. Backend executes tool only if approved. This keeps approval in frontend flow.
  - **Actually:** Tools are called by agents during `run()`. Agent runs in backend. So backend needs to request approval. **Solution:** Backend emits event via Tauri `AppHandle::emit("tool_approval_needed", data)` → frontend listens, shows modal, replies via `invoke('tool_approval_response', { id, approved })` → backend resumes tool execution via channel/async wait.
  - **Implement:** In `src/tools/base.py`, `execute()` checks `requires_approval()` → if true, emits Tauri event (via HTTP to local Tauri endpoint or direct Rust call). For simplicity: add `/internal/tool/approval` endpoint in FastAPI that Tauri calls via `invoke` from frontend? **Best:** Use Tauri's `AppHandle` from Rust to emit to frontend, but Python can't easily access it. **Pragmatic:** Add `approval_callback` to `Tool.execute()` — agent provides callback that uses `httpx` to POST to `http://localhost:18765/tool/approval-request`, frontend polls, responds. Keep it simple for v1.
  - **For plan:** Implement `ToolApprovalServer` in Python (FastAPI sub-app) with `/request`, `/respond`, `/poll`. Frontend polls `/poll`, shows modal, POSTs `/respond`. Tool `execute` awaits response.

- [ ] **Step 4: Implement audit log viewer in `frontend/app.js`**
  - `loadAuditLog()` calls `invoke('tool_get_audit_log')`, renders table
  - Auto-refresh every 10s

- [ ] **Step 5: Style in `frontend/style.css`**
  - Modal: centered, backdrop blur, Turkish labels
  - Audit table: monospace for hashes, color-coded status (success/error/denied)

- [ ] **Step 6: Verify** — run `cargo tauri dev`, test approval flow manually

- [ ] **Step 7: Commit**
  ```bash
  git add frontend/
  git commit -m "feat(frontend): Tool approval modal and audit log viewer"
  ```

---

### Task 10: E2E Tests & Integration Verification

**Files:**
- Modify: `tests/test_e2e.py`
- Create: `tests/test_tools_integration.py`

**Interfaces:**
- Consumes: All previous tasks
- Produces: Comprehensive test coverage

- [ ] **Step 1: Write failing integration tests**
  - `test_web_search_via_research_agent`
  - `test_browser_navigate_screenshot_via_research_agent`
  - `test_filesystem_read_write_via_system_agent`
  - `test_shell_echo_via_system_agent`
  - `test_desktop_screenshot_via_system_agent`
  - `test_destructive_tool_requires_approval` (mock approval = false → expect denial)
  - `test_audit_log_contains_all_invocations`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Fix any integration issues** (tool wiring, approval flow, audit logging)

- [ ] **Step 4: Run all tests**
  Run: `python -m pytest tests/ -v -p no:cacheprovider`
  Expected: All PASS (target: ~60+ tests)

- [ ] **Step 5: Run cargo check and tauri build**
  Run: `cargo check` && `cargo tauri build`
  Expected: PASS, 3 bundles created

- [ ] **Step 6: Commit**
  ```bash
  git add tests/
  git commit -m "test: E2E integration tests for web/computer tools"
  ```

---

### Task 11: Documentation & System Dependencies

**Files:**
- Create: `docs/TOOLS.md` (tool reference)
- Modify: `README.md` (update features, system deps)
- Modify: `src-tauri/Cargo.toml` (verify dialog feature)

**Interfaces:**
- Consumes: All implementation
- Produces: User-facing docs

- [ ] **Step 1: Write `docs/TOOLS.md`** — each tool: name, description, risk level, actions, params, example usage, approval behavior
- [ ] **Step 2: Update `README.md`** — new features, system dependencies (playwright, xdotool, wmctrl, maim, xclip), install commands for Ubuntu/Fedora/Arch
- [ ] **Step 3: Verify `Cargo.toml`** has `dialog` feature (already done in Task 8)
- [ ] **Step 4: Commit**
  ```bash
  git add docs/TOOLS.md README.md
  git commit -m "docs: Tool reference and system dependencies"
  ```

---

## Execution Notes

- **Order matters:** Tasks 1→6 (tools) can be parallelized after Task 1. Tasks 7→10 depend on 1→6.
- **System deps for CI/build:** `playwright install chromium`; Linux packages: `xdotool`, `wmctrl`, `maim` (or `scrot`), `xclip` (X11) / `wl-copy` (Wayland). Document in README.
- **Playwright in AppImage:** Use `tauri-bundler` `external-bin` or install at runtime. For v1, document as system dependency.
- **Approval flow:** The async approval wait in `Tool.execute()` needs a timeout (default 60s) → if no response, treat as denied.
- **Audit log privacy:** Hash params/results (SHA256) to avoid logging secrets. Store only hashes.

---

## Self-Review Checklist (Post-Plan)

- [ ] Spec coverage: All 5 tools + audit + approval + agent wiring + frontend covered? ✅
- [ ] Step scan: Each step unambiguous? ✅
- [ ] Type consistency: `ToolResult`, `RiskLevel`, `AuditEntry` used consistently? ✅
- [ ] Review Focus: 5 failure modes each have test in owning task? ✅
- [ ] Proportion: Plan length reasonable for scope? ✅

---

**Plan saved to:** `docs/superpowers/plans/2026-11-29-agent-tools-web-computer.md`

**Execution method:** Native (already confirmed). Starting implementation now.