# Advanced Features: Configurable Security, Autonomous Mode, Group Chat, Fun Mode

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add configurable security levels (global + per-tool), multiple autonomous operation modes, Discord-style group chat with multi-agent bubbles, and fun personality mode for all agents.

**Architecture:** 
- **Security**: `SecurityPolicy` class with global `SecurityLevel` enum + per-tool overrides persisted in JSON config. Tools check policy before execution.
- **Autonomous**: `AutonomousMode` enum (OFF, AGENT_DECIDES, USER_TRIGGERED, TASK_BASED) + `AutonomyController` managing approval bypass. Integrated into `Tool.execute()` flow.
- **Group Chat**: New `GroupChatSession` managing multiple agents per conversation. Frontend renders multi-bubble layout with agent avatars/colors. Supervisor coordinates turn-taking.
- **Fun Mode**: `PersonalityMode` enum (PROFESSIONAL, FUN) swapping `system_prompt` at runtime. All agents get `fun_prompt` variant with emojis, casual tone, humor.

**Tech Stack:** Python: `pydantic` for config models, `asyncio` for group chat coordination. Tauri: new IPC for config persistence. Frontend: CSS Grid for multi-bubble layout, agent avatar system.

**Spec:** This plan implements the design agreed in conversation @471-@473.

## Global Constraints

- Python 3.11+, async/await throughout
- All config persisted to `~/.config/grok-multiagent/settings.json`
- Turkish language for all user-facing strings
- No breaking changes to existing agent/tool APIs
- Backward compatible: default settings match current behavior (Dengeli, OFF, PROFESSIONAL)
- Group chat sessions stored in chat_history alongside 1:1 sessions

## Review Focus

1. **Security policy bypass** — Tools must never execute DESTRUCTIVE actions when policy=PARANOID without approval; test: set policy=PARANOID, attempt shell `rm -rf` → expect approval prompt
2. **Autonomous mode leak** — When mode=OFF, no tool should bypass approval; test: enable AGENT_DECIDES, verify shell `echo test` runs without prompt, then disable → expect prompt
3. **Group chat message ordering** — Messages from multiple agents must be ordered by timestamp, not agent; test: 3 agents respond simultaneously → verify chronological order in UI
4. **Fun mode persistence** — Personality mode must survive app restart; test: set FUN, restart app → verify agents use fun prompts
5. **Config migration** — Settings JSON must handle missing fields gracefully; test: delete config, start app → defaults applied, no crash

---

### Task 1: Security Policy System (Config + Enforcement)

**Files:**
- Create: `src/security/policy.py`
- Create: `src/security/__init__.py`
- Modify: `src/tools/base.py` (add policy check)
- Modify: `src/tools/shell.py`, `src/tools/filesystem.py`, `src/tools/desktop.py` (use policy)
- Create: `tests/test_security_policy.py`

**Interfaces:**
- Consumes: `RiskLevel` from tools.base
- Produces: 
  - `SecurityLevel` enum: `PARANOID`, `BALANCED`, `PERMISSIVE`
  - `SecurityPolicy` class: `global_level`, `tool_overrides: dict[str, SecurityLevel]`, `should_approve(tool_name, risk_level) -> bool`, `get_effective_level(tool_name) -> SecurityLevel`
  - `SecurityConfig` pydantic model for persistence

- [ ] **Step 1: Write failing tests** in `tests/test_security_policy.py`
  - `test_security_level_enum_values`
  - `test_policy_global_level_paranoid_requires_approval_for_all`
  - `test_policy_global_level_permissive_no_approval`
  - `test_policy_tool_override_shell_paranoid_others_balanced`
  - `test_policy_should_approve_returns_correct_bool`
  - `test_config_persistence_roundtrip`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/security/policy.py`**
  - `SecurityLevel` enum with Turkish descriptions
  - `SecurityPolicy` class with logic: PARANOID → always approve for WRITE/EXECUTE/DESTRUCTIVE; BALANCED → approve for DESTRUCTIVE only; PERMISSIVE → never approve
  - Tool override: if tool in overrides, use override level instead of global
  - `SecurityConfig` pydantic model with JSON serialization
  - `load_config()` / `save_config()` using `~/.config/grok-multiagent/settings.json`

- [ ] **Step 4: Modify `src/tools/base.py`**
  - Add `security_policy: SecurityPolicy | None` to `Tool` constructor
  - In `execute()`: check `policy.should_approve(self.name, self.risk_level)` before approval flow
  - If policy says no approval needed, skip approval entirely

- [ ] **Step 5: Update tool constructors** in shell.py, filesystem.py, desktop.py to accept policy

- [ ] **Step 6: Run tests to verify they pass**

- [ ] **Step 7: Commit**

---

### Task 2: Autonomous Mode Controller

**Files:**
- Create: `src/autonomy/controller.py`
- Create: `src/autonomy/__init__.py`
- Modify: `src/tools/base.py` (integrate autonomy check)
- Create: `tests/test_autonomy.py`

**Interfaces:**
- Consumes: `SecurityPolicy`, `Tool`
- Produces:
  - `AutonomousMode` enum: `OFF`, `AGENT_DECIDES`, `USER_TRIGGERED`, `TASK_BASED`
  - `AutonomyController` class: `mode`, `active_task_id`, `is_autonomous(tool_name, context) -> bool`, `start_task(task_id)`, `end_task()`
  - `AutonomyContext` dataclass for passing context to tools

- [ ] **Step 1: Write failing tests** in `tests/test_autonomy.py`
  - `test_autonomous_mode_enum_values`
  - `test_mode_off_never_autonomous`
  - `test_mode_agent_decides_always_autonomous`
  - `test_mode_user_triggered_requires_trigger`
  - `test_mode_task_based_active_task_is_autonomous`
  - `test_autonomy_context_passed_to_tools`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/autonomy/controller.py`**
  - `AutonomousMode` enum
  - `AutonomyController` with mode state, active task tracking
  - `is_autonomous(tool_name, context)` logic per mode
  - `AutonomyContext` with `mode`, `task_id`, `user_triggered`, `agent_name`

- [ ] **Step 4: Modify `src/tools/base.py`**
  - Tool.execute() receives `AutonomyContext` 
  - If `controller.is_autonomous(tool_name, context)` → skip approval even if policy requires it
  - Log autonomy bypass in audit log

- [ ] **Step 5: Run tests to verify they pass**

- [ ] **Step 6: Commit**

---

### Task 3: Group Chat Session & Multi-Agent Coordination

**Files:**
- Create: `src/group_chat/session.py`
- Create: `src/group_chat/coordinator.py`
- Create: `src/group_chat/__init__.py`
- Modify: `src/agent_registry.py` (add group chat methods)
- Modify: `src/supervisor.py` (add group coordination)
- Modify: `src/chat_history.py` (support group sessions)
- Create: `tests/test_group_chat.py`

**Interfaces:**
- Consumes: `AgentRegistry`, `SupervisorAgent`, `ChatHistory`
- Produces:
  - `GroupChatSession` class: `session_id`, `participants: list[str]`, `turn_order`, `current_turn`
  - `GroupCoordinator` class: `start_group_chat(participants)`, `next_turn(message)`, `broadcast_to_all(message)`
  - `GroupMessage` dataclass: `agent_name`, `content`, `timestamp`, `turn_number`

- [ ] **Step 1: Write failing tests** in `tests/test_group_chat.py`
  - `test_group_session_creation_with_participants`
  - `test_turn_order_rotation`
  - `test_coordinator_broadcasts_to_all`
  - `test_group_message_persisted_in_history`
  - `test_supervisor_routes_in_group_context`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/group_chat/session.py`**
  - `GroupChatSession` with participant list, turn management
  - `GroupMessage` with agent attribution

- [ ] **Step 4: Implement `src/group_chat/coordinator.py`**
  - `GroupCoordinator` managing multiple group sessions
  - `start_group_chat(participants)` creates session, returns session_id
  - `process_message(session_id, user_message)` → routes to current turn agent
  - Turn rotation: after each agent responds, move to next

- [ ] **Step 5: Modify `src/supervisor.py`**
  - Add `route_group(message, participants)` → returns next agent in turn order
  - Group context awareness in `_call_model`

- [ ] **Step 6: Modify `src/chat_history.py`**
  - Add `is_group` flag to sessions
  - Store participant list in session metadata

- [ ] **Step 7: Run tests to verify they pass**

- [ ] **Step 8: Commit**

---

### Task 4: Personality Mode (Professional ↔ Fun)

**Files:**
- Create: `src/personality/mode.py`
- Create: `src/personality/prompts.py`
- Create: `src/personality/__init__.py`
- Modify: `src/base_agent.py` (personality-aware prompt selection)
- Modify: `src/agents/*.py` (add fun_prompt variants)
- Create: `tests/test_personality.py`

**Interfaces:**
- Consumes: `BaseAgent`, config persistence
- Produces:
  - `PersonalityMode` enum: `PROFESSIONAL`, `FUN`
  - `PersonalityManager` class: `current_mode`, `get_prompt(agent_role, mode) -> str`, `toggle_mode()`
  - Fun prompts for all 6 agents (supervisor, code, research, writer, analyst, system)

- [ ] **Step 1: Write failing tests** in `tests/test_personality.py`
  - `test_personality_mode_enum`
  - `test_professional_mode_uses_original_prompts`
  - `test_fun_mode_uses_fun_prompts`
  - `test_mode_persistence_across_restart`
  - `test_all_agents_have_fun_variants`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement `src/personality/prompts.py`**
  - Dictionary mapping `agent_role` → `{PROFESSIONAL: "...", FUN: "..."}` 
  - Fun prompts: emojis, casual Turkish ("slm", "naber", "kafam karıştı"), humor, self-deprecation
  - Each agent gets distinct personality (code=geeky, writer=dramatic, analyst=overthinking, etc.)

- [ ] **Step 4: Implement `src/personality/mode.py`**
  - `PersonalityMode` enum
  - `PersonalityManager` with config persistence
  - `get_prompt(role, mode)` returns appropriate prompt

- [ ] **Step 5: Modify `src/base_agent.py`**
  - Add `personality_mode` parameter
  - `run()` uses `PersonalityManager.get_prompt(self.role, mode)` for system_prompt

- [ ] **Step 6: Update all agent files** to register fun_prompt variants

- [ ] **Step 7: Run tests to verify they pass**

- [ ] **Step 8: Commit**

---

### Task 5: Frontend - Settings Panel, Group Chat UI, Fun Mode Toggle

**Files:**
- Modify: `frontend/index.html` (settings modal, group chat layout, fun toggle)
- Modify: `frontend/app.js` (settings logic, group chat rendering, personality)
- Modify: `frontend/style.css` (multi-bubble layout, agent avatars, settings panel)

**Interfaces:**
- Consumes: Tauri IPC for config, group chat API endpoints
- Produces: 
  - Settings panel with: Global security slider, per-tool overrides, autonomous mode selector, fun mode toggle
  - Group chat view: message bubbles with agent avatar/color, turn indicator
  - Fun mode indicator in topbar

- [ ] **Step 1: Add settings modal HTML** in `index.html`
  - Tabs: Güvenlik, Otonom, Kişizlik
  - Security: radio group (Paranoyak/Dengeli/Serbest) + per-tool select dropdowns
  - Autonomy: radio group (Kapalı/Agent Kararlar/Kullanıcı Tetikli/Görev Bazlı)
  - Personality: toggle switch (Profesyonel ↔ Eğlence)

- [ ] **Step 2: Implement group chat message rendering** in `app.js`
  - `renderGroupMessage(agent, content, turn)` with avatar, color, timestamp
  - CSS Grid layout for bubble flow
  - Turn indicator (whose turn it is)

- [ ] **Step 3: Add group chat API calls** in `app.js`
  - `startGroupChat(participants)` → POST /chat/group/start
  - `sendGroupMessage(session_id, message)` → POST /chat/group/message

- [ ] **Step 4: Implement settings persistence** in `app.js`
  - `loadSettings()` on init, `saveSettings()` on change
  - IPC calls to Tauri for config read/write

- [ ] **Step 5: Style in `style.css`**
  - `.msg.group` with avatar circle, agent color border
  - Settings modal: tabbed, responsive
  - Fun mode indicator: 🎉 emoji in topbar when active

- [ ] **Step 6: Manual verification** — run `cargo tauri dev`, test all features

- [ ] **Step 7: Commit**

---

### Task 6: Backend API Endpoints for Group Chat & Config

**Files:**
- Modify: `src/main.py` (new endpoints)
- Create: `tests/test_api_group_chat.py`

**Interfaces:**
- Consumes: `GroupCoordinator`, `SecurityPolicy`, `PersonalityManager`
- Produces:
  - `POST /chat/group/start` → `{session_id, participants}`
  - `POST /chat/group/message` → `{responses: [{agent, content}]}`
  - `GET /config` → current settings
  - `POST /config` → save settings

- [ ] **Step 1: Write failing tests** in `tests/test_api_group_chat.py`
  - `test_group_chat_start_returns_session`
  - `test_group_chat_message_routes_to_agents`
  - `test_config_get_returns_current`
  - `test_config_post_persists_changes`

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement endpoints in `src/main.py`**
  - Group chat endpoints using `GroupCoordinator`
  - Config endpoints using `SecurityPolicy`, `AutonomyController`, `PersonalityManager`

- [ ] **Step 4: Run tests to verify they pass**

- [ ] **Step 5: Commit**

---

### Task 7: Integration Tests & E2E Verification

**Files:**
- Modify: `tests/test_e2e.py`
- Create: `tests/test_integration_advanced.py`

**Interfaces:**
- Consumes: All previous tasks
- Produces: Comprehensive test coverage

- [ ] **Step 1: Write integration tests**
  - `test_security_policy_blocks_destructive_when_paranoid`
  - `test_autonomous_mode_agent_decides_bypasses_approval`
  - `test_group_chat_three_agents_conversation`
  - `test_fun_mode_all_agents_use_emojis`
  - `test_settings_persist_across_restart`

- [ ] **Step 2: Run all tests**
  Run: `python -m pytest tests/ -v -p no:cacheprovider`
  Expected: All PASS (target: ~150+ tests)

- [ ] **Step 3: Run cargo check and tauri build**
  Run: `cargo check` && `cargo tauri build`
  Expected: PASS, 3 bundles created

- [ ] **Step 4: Commit**

---

### Task 8: Documentation & Release

**Files:**
- Create: `docs/ADVANCED_FEATURES.md`
- Modify: `README.md` (add new features)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: All implementation
- Produces: User-facing documentation

- [ ] **Step 1: Write `docs/ADVANCED_FEATURES.md`** — security levels, autonomous modes, group chat usage, fun mode
- [ ] **Step 2: Update `README.md`** with feature overview and screenshots
- [ ] **Step 3: Create GitHub Release v1.2.0** with bundles
- [ ] **Step 4: Commit**

---

## Execution Notes

- **Order**: Tasks 1-4 (backend core) can be parallelized after Task 1. Tasks 5-6 depend on 1-4.
- **Config file**: `~/.config/grok-multiagent/settings.json` with structure:
  ```json
  {
    "security": {"global": "BALANCED", "overrides": {"shell": "PARANOID"}},
    "autonomy": {"mode": "OFF"},
    "personality": {"mode": "PROFESSIONAL"}
  }
  ```
- **Group chat storage**: Extend `chat_history.py` with `is_group`, `participants` fields
- **Agent colors**: Pre-defined palette for consistent avatars (code=blue, research=green, writer=purple, analyst=orange, system=red, supervisor=teal)

---

## Self-Review Checklist (Post-Plan)

- [ ] Spec coverage: All 4 features + settings persistence + API covered? ✅
- [ ] Step scan: Each step unambiguous? ✅
- [ ] Type consistency: `SecurityLevel`, `AutonomousMode`, `PersonalityMode` used consistently? ✅
- [ ] Review Focus: 5 failure modes each have test in owning task? ✅
- [ ] Proportion: Plan length reasonable for scope? ✅

---

**Plan saved to:** `docs/superpowers/plans/2026-11-29-advanced-features.md`

**Execution method:** Native (already confirmed). Ready to start implementation.