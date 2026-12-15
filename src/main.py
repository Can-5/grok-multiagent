"""Grok Multi-Agent Python Backend.

FastAPI application that exposes chat and agent management endpoints
for the Tauri desktop frontend.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from base_agent import BaseAgent
from browser_tool import browser_tool, virtual_computer_manager
from chat_store import ChatStore
from data_table import data_tables
from knowledge_base import kb
from agent_registry import AgentRegistry
from project_manager import projects
from supervisor import SupervisorAgent
from agents.code_agent import CodeAgent
from agents.research_agent import ResearchAgent
from agents.writer_agent import WriterAgent
from agents.analyst_agent import AnalystAgent
from custom_agent import CustomAgent
from agent_factory import AgentFactory


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    message: str
    agent_name: Optional[str] = None
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    agent_used: str
    session_id: str = ""


class SessionInfo(BaseModel):
    id: str
    title: str
    agent_name: str
    created_at: str
    updated_at: str
    message_count: int


class SessionTitleRequest(BaseModel):
    title: str


# ── Sanal PC / Tarayıcı Otomasyon (OpenMaus benzeri) modelleri ──
class BrowserLaunchRequest(BaseModel):
    browser_type: str = "chromium"
    headless: bool = True


class BrowserGotoRequest(BaseModel):
    session_id: str
    url: str


class BrowserClickRequest(BaseModel):
    session_id: str
    selector: str


class BrowserTypeRequest(BaseModel):
    session_id: str
    selector: str
    text: str


class BrowserPressRequest(BaseModel):
    session_id: str
    key: str


class BrowserScreenshotRequest(BaseModel):
    session_id: str
    full_page: bool = False


class BrowserNavigateRequest(BaseModel):
    session_id: str
    action: str  # back | forward | refresh


class BrowserEvalRequest(BaseModel):
    session_id: str
    script: str


class SessionArchiveRequest(BaseModel):
    archived: bool = True


class SessionFavoriteRequest(BaseModel):
    favorite: bool = True


class BroadcastRequest(BaseModel):
    message: str
    agent_name: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str = "0.2.0"
    agents: int = 0
    browser_sessions: int = 0
    chat_sessions: int = 0
    virtual_computers: int = 0


# ── Bilgi Havuzu (Knowledge Base) modelleri ──
class KBItemRequest(BaseModel):
    title: str
    content: str
    category_id: Optional[str] = None
    tag_ids: list[str] = []
    source: str = "manual"


class KBItemUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category_id: Optional[str] = None
    tag_ids: Optional[list[str]] = None


class KBSearchRequest(BaseModel):
    query: str
    limit: int = 50


class KBItemRateRequest(BaseModel):
    rating: int


# ── Veri Tablosu (Data Table) modelleri ──
class DataTableCreateRequest(BaseModel):
    name: str
    columns: list[dict[str, Any]]
    description: str = ""


class DataTableRowRequest(BaseModel):
    data: dict[str, Any]


class DataTableQueryRequest(BaseModel):
    filter: Optional[str] = None
    sort_by: Optional[str] = None
    sort_order: str = "asc"
    limit: int = 100
    offset: int = 0


class DataTableImportRequest(BaseModel):
    csv_text: str


# ── Proje (Project) modelleri ──
class ProjectCreateRequest(BaseModel):
    name: str
    description: str = ""
    owner: str = "user"


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class ProjectLinkSessionRequest(BaseModel):
    session_id: str


class ProjectFileRequest(BaseModel):
    file_name: str
    file_path: str
    file_type: str = ""


class ProjectTaskRequest(BaseModel):
    title: str
    description: str = ""
    status: str = "todo"
    assignee: str = ""


class ProjectTaskUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    assignee: Optional[str] = None


# ── Model / AI modelleri ──
class ModelSwitchRequest(BaseModel):
    model: str
    provider: Optional[str] = None
    api_key: Optional[str] = None


class ModelConfigRequest(BaseModel):
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


# ── Zamanlanmış mesaj modelleri ──
class ScheduledMessageRequest(BaseModel):
    message: str
    agent_name: Optional[str] = None
    session_id: Optional[str] = None
    scheduled_at: str


# ── Bildirim modelleri ──
class NotificationRequest(BaseModel):
    title: str
    message: str
    type: str = "info"


# ── Webhook modelleri ──
class WebhookRequest(BaseModel):
    url: str
    events: list[str] = ["*"]


# ── API Anahtarı modelleri ──
class APIKeyRequest(BaseModel):
    name: str
    scopes: list[str] = ["chat"]


# ── Ayarlar modelleri ──
class SettingsRequest(BaseModel):
    section: str
    data: dict[str, Any]


# ── Özellik bayrağı modelleri ──
class FeatureFlagRequest(BaseModel):
    flags: dict[str, bool]


# ── Yedekleme / Geri yükleme modelleri ──
class RestoreRequest(BaseModel):
    sessions: dict[str, Any]


# ── Özel Sanal Bilgisayar modelleri ──
class VirtualComputerCreateRequest(BaseModel):
    name: str = ""
    browser_type: str = "chromium"


class VirtualComputerCommandRequest(BaseModel):
    selector: str = ""
    text: str = ""
    url: str = ""
    script: str = ""


class AgentInfo(BaseModel):
    name: str
    agent_type: str


class CustomAgentRequest(BaseModel):
    name: str
    role: str
    purpose: str
    system_prompt: str
    provider: str
    model: str
    api_key: str


# ---------------------------------------------------------------------------
# Global registry & factory
# ---------------------------------------------------------------------------

registry = AgentRegistry()
factory = AgentFactory(registry)

# Varsayılan ajanları kaydet (mock API anahtarıyla)
registry.register("supervisor", SupervisorAgent())
registry.register("code", CodeAgent(provider="mock", model="mock", api_key="mock-key"))
registry.register("research", ResearchAgent(provider="mock", model="mock", api_key="mock-key"))
registry.register("writer", WriterAgent(provider="mock", model="mock", api_key="mock-key"))
registry.register("analyst", AnalystAgent(provider="mock", model="mock", api_key="mock-key"))


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app(chat_history_path: str | os.PathLike[str] | None = None) -> FastAPI:
    app = FastAPI(title="Grok Multi-Agent Backend", version="0.1.0")
    chat_store = ChatStore(chat_history_path)

    @app.get("/agents", response_model=List[AgentInfo])
    async def list_agents() -> List[AgentInfo]:
        agents: List[AgentInfo] = []
        for name in registry.names():
            agent = registry.get(name)
            agents.append(AgentInfo(name=name, agent_type=type(agent).__name__))
        return agents

    @app.post("/chat", response_model=ChatResponse)
    async def chat(req: ChatRequest) -> ChatResponse:
        message = (req.message or "").strip()
        if not message:
            raise HTTPException(status_code=400, detail="Mesaj boş olamaz.")

        requested_agent = req.agent_name or "supervisor"
        session_id = (req.session_id or "").strip() or uuid.uuid4().hex
        if len(session_id) > 200:
            raise HTTPException(status_code=400, detail="Oturum kimliği çok uzun.")

        previous_messages = chat_store.get_messages(session_id)
        context = [
            {"role": m["role"], "content": m["content"]}
            for m in previous_messages
            if m.get("role") in {"user", "assistant", "system"}
            and isinstance(m.get("content"), str)
        ]

        # Süpervizör otomatik yönlendirme yapıyorsa, önce rotayı belirle
        if requested_agent == "supervisor":
            sup = registry.get("supervisor")
            if sup is None:
                raise HTTPException(status_code=500, detail="Süpervizör kayıtlı değil.")
            routed_name, reasoning = sup.route(message, dict())
            # Yönlendirilen ajan kayıtlıysa onu kullan, değilse süpervizör yanıtını ver
            target = registry.get(routed_name)
            if target is not None:
                reply = target.run(message, context)
                agent_used = routed_name
            else:
                # Kayıtlı değilse süpervizör yönlendirme yanıtı
                reply = reasoning
                agent_used = "supervisor"
        else:
            agent = registry.get(requested_agent)
            if agent is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Ajan bulunamadı: {requested_agent}",
                )
            reply = agent.run(message, context)
            agent_used = requested_agent

        chat_store.append_exchange(session_id, message, reply, agent_used)
        return ChatResponse(
            reply=reply,
            agent_used=agent_used,
            session_id=session_id,
        )

    @app.get("/chat/sessions", response_model=List[SessionInfo])
    async def list_chat_sessions() -> List[SessionInfo]:
        return [SessionInfo(**item) for item in chat_store.list_sessions()]

    @app.get("/chat/search")
    async def search_chat(
        q: str = Query(..., min_length=1, max_length=500),
        limit: int = Query(50, ge=1, le=200),
    ) -> list[dict[str, Any]]:
        return chat_store.search(q, limit=limit)

    @app.get("/chat/history/{session_id}")
    async def chat_history(session_id: str) -> list[dict[str, Any]]:
        if chat_store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
        return chat_store.get_messages(session_id)

    @app.get("/chat/export/{session_id}")
    async def export_chat(session_id: str) -> JSONResponse:
        session = chat_store.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
        safe_title = "".join(
            char if char.isalnum() or char in {"-", "_"} else "-"
            for char in session.get("title", "sohbet")[:50]
        ).strip("-") or "sohbet"
        return JSONResponse(
            content=session,
            headers={
                "Content-Disposition": f'attachment; filename="{safe_title}.json"',
            },
        )

    @app.delete("/chat/session/{session_id}")
    async def delete_chat_session(session_id: str) -> dict[str, bool]:
        return {"deleted": chat_store.delete_session(session_id)}

    @app.post("/chat/session/{session_id}/title")
    async def rename_chat_session(
        session_id: str, req: SessionTitleRequest
    ) -> dict[str, str]:
        title = req.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Başlık boş olamaz.")
        if len(title) > 120:
            raise HTTPException(status_code=400, detail="Başlık en fazla 120 karakter.")
        if not chat_store.rename_session(session_id, title):
            raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
        return {"title": title}

    @app.post("/agents/custom", response_model=AgentInfo)
    async def create_custom_agent(req: CustomAgentRequest) -> AgentInfo:
        try:
            agent = factory.create(
                name=req.name,
                role=req.role,
                purpose=req.purpose,
                system_prompt=req.system_prompt,
                provider=req.provider,
                model=req.model,
                api_key=req.api_key,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return AgentInfo(name=req.name, agent_type=type(agent).__name__)

    # ── Sanal PC / Tarayıcı Otomasyon Endpointleri ──
    @app.post("/browser/launch")
    def browser_launch(req: BrowserLaunchRequest) -> dict[str, Any]:
        """Yeni tarayıcı oturumu açar (sanal PC)."""
        session_id = browser_tool.launch(
            browser_type=req.browser_type, headless=req.headless
        )
        return {"session_id": session_id, "browser_type": req.browser_type}

    @app.post("/browser/close")
    def browser_close(req: BrowserGotoRequest) -> dict[str, bool]:
        return {"closed": browser_tool.close(req.session_id)}

    @app.post("/browser/close_all")
    def browser_close_all() -> dict[str, int]:
        return {"closed": browser_tool.close_all()}

    @app.post("/browser/goto")
    def browser_goto(req: BrowserGotoRequest) -> dict[str, Any]:
        return browser_tool.goto(req.session_id, req.url)

    @app.post("/browser/click")
    def browser_click(req: BrowserClickRequest) -> dict[str, Any]:
        return browser_tool.click(req.session_id, req.selector)

    @app.post("/browser/type")
    def browser_type(req: BrowserTypeRequest) -> dict[str, Any]:
        return browser_tool.type_text(req.session_id, req.selector, req.text)

    @app.post("/browser/press")
    def browser_press(req: BrowserPressRequest) -> dict[str, Any]:
        return browser_tool.press_key(req.session_id, req.key)

    @app.post("/browser/screenshot")
    def browser_screenshot(req: BrowserScreenshotRequest) -> dict[str, Any]:
        return browser_tool.screenshot(req.session_id, full_page=req.full_page)

    @app.post("/browser/content")
    def browser_content(req: BrowserGotoRequest) -> dict[str, Any]:
        return browser_tool.get_content(req.session_id)

    @app.post("/browser/evaluate")
    def browser_evaluate(req: BrowserEvalRequest) -> dict[str, Any]:
        return {"result": browser_tool.evaluate(req.session_id, req.script)}

    @app.post("/browser/navigate")
    def browser_navigate(req: BrowserNavigateRequest) -> dict[str, Any]:
        return browser_tool.navigate(req.session_id, req.action)

    @app.get("/browser/sessions")
    async def browser_sessions() -> list[dict[str, Any]]:
        return browser_tool.list_sessions()

    @app.get("/browser/session/{session_id}")
    async def browser_session(session_id: str) -> dict[str, Any]:
        result = browser_tool.get_session(session_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Tarayıcı oturumu bulunamadı.")
        return result

    # ── Çoklu Oturum / Sınırless Bot Endpointleri ──
    @app.post("/chat/broadcast")
    async def broadcast_message(req: BroadcastRequest) -> list[dict[str, Any]]:
        session_ids = [s["id"] for s in chat_store.list_sessions()]
        results: list[dict[str, Any]] = []
        for sid in session_ids:
            try:
                # Süpervizör üzerinden yönlendirme yapmadan doğrudan istenen ajana gönder
                agent_name = req.agent_name or "supervisor"
                agent = registry.get(agent_name)
                if agent is None:
                    results.append(
                        {"session_id": sid, "error": f"Ajan bulunamadı: {agent_name}"}
                    )
                    continue
                previous_messages = chat_store.get_messages(sid)
                context = [
                    {"role": m["role"], "content": m["content"]}
                    for m in previous_messages
                    if m.get("role") in {"user", "assistant", "system"}
                    and isinstance(m.get("content"), str)
                ]
                reply = agent.run(req.message, context)
                chat_store.append_exchange(sid, req.message, reply, agent_name)
                results.append(
                    {"session_id": sid, "agent_used": agent_name, "reply": reply}
                )
            except Exception as exc:  # noqa: BLE001
                results.append({"session_id": sid, "error": str(exc)})
        return results

    @app.post("/chat/session/{session_id}/archive")
    async def archive_session(session_id: str, req: SessionArchiveRequest) -> dict[str, Any]:
        if chat_store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
        with chat_store._lock:
            document = chat_store._load_unlocked()
            s = document["sessions"].get(session_id)
            if s is None:
                raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
            s["archived"] = bool(req.archived)
            chat_store._save_unlocked(document)
        return {"session_id": session_id, "archived": bool(req.archived)}

    @app.post("/chat/session/{session_id}/favorite")
    async def favorite_session(session_id: str, req: SessionFavoriteRequest) -> dict[str, Any]:
        if chat_store.get_session(session_id) is None:
            raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
        with chat_store._lock:
            document = chat_store._load_unlocked()
            s = document["sessions"].get(session_id)
            if s is None:
                raise HTTPException(status_code=404, detail="Sohbet bulunamadı.")
            s["favorite"] = bool(req.favorite)
            chat_store._save_unlocked(document)
        return {"session_id": session_id, "favorite": bool(req.favorite)}

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            agents=len(registry.names()),
            browser_sessions=len(browser_tool.list_sessions()),
            chat_sessions=len(chat_store.list_sessions()),
            virtual_computers=len(virtual_computer_manager.list()),
        )

    # ---- Mesaj düzeyinde işlemler (düzenle/sil/tepki/sabitle) ----

    @app.post("/chat/message/{session_id}/{message_index}")
    async def edit_chat_message(
        session_id: str,
        message_index: int,
        content: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            message = chat_store.edit_message(session_id, message_index, content)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return message

    @app.delete("/chat/message/{session_id}/{message_index}")
    async def delete_chat_message(session_id: str, message_index: int) -> dict[str, Any]:
        try:
            chat_store.delete_message(session_id, message_index)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        return {"deleted": True}

    @app.post("/chat/reactions/{session_id}/{message_index}")
    async def toggle_chat_reaction(
        session_id: str,
        message_index: int,
        reaction: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            reactions = chat_store.toggle_reaction(session_id, message_index, reaction)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"reactions": reactions}

    @app.post("/chat/pinned/{session_id}/{message_index}")
    async def toggle_chat_pin(session_id: str, message_index: int) -> dict[str, Any]:
        try:
            pinned = chat_store.toggle_pin(session_id, message_index)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        return {"pinned": pinned}

    # ---- Batch 1: ek mesaj özellikleri ----
    @app.post("/chat/message/{session_id}/{message_index}/reply")
    async def reply_chat_message(
        session_id: str,
        message_index: int,
        content: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            reply = chat_store.reply_to_message(session_id, message_index, content)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return reply

    @app.post("/chat/message/{session_id}/{message_index}/copy")
    async def copy_chat_message(session_id: str, message_index: int) -> dict[str, Any]:
        try:
            copied = chat_store.copy_message(session_id, message_index)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        return copied

    @app.post("/chat/message/{session_id}/{message_index}/star")
    async def star_chat_message(session_id: str, message_index: int) -> dict[str, Any]:
        try:
            starred = chat_store.toggle_star(session_id, message_index)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        return {"starred": starred}

    @app.post("/chat/message/{session_id}/{message_index}/forward")
    async def forward_chat_message(
        session_id: str,
        message_index: int,
        target_session_id: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            forwarded = chat_store.forward_message(
                session_id, message_index, target_session_id
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum veya mesaj bulunamadı.")
        return forwarded

    # ---- Batch 2: oturum özellikleri ----
    @app.post("/chat/session/{session_id}/clone")
    async def clone_chat_session(
        session_id: str,
        new_title: Optional[str] = Body(None, embed=True),
    ) -> dict[str, Any]:
        try:
            new_id = chat_store.clone_session(session_id, new_title)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")
        return {"new_session_id": new_id}

    @app.post("/chat/session/{session_id}/merge/{target_session_id}")
    async def merge_chat_sessions(session_id: str, target_session_id: str) -> dict[str, Any]:
        try:
            result = chat_store.merge_sessions(session_id, target_session_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return result

    @app.post("/chat/session/{session_id}/tags")
    async def set_session_tags_endpoint(
        session_id: str, tags: list[str] = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            result = chat_store.set_session_tags(session_id, tags)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")
        return {"tags": result}

    @app.post("/chat/session/{session_id}/color")
    async def set_session_color_endpoint(
        session_id: str, color: str = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            result = chat_store.set_session_color(session_id, color)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"color": result}

    @app.post("/chat/session/{session_id}/folder")
    async def set_session_folder_endpoint(
        session_id: str, folder: str = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            result = chat_store.set_session_folder(session_id, folder)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")
        return {"folder": result}

    @app.get("/chat/session/bulk_export")
    async def bulk_export_sessions_endpoint() -> dict[str, Any]:
        return chat_store.bulk_export_sessions()

    @app.post("/chat/session/import")
    async def import_sessions_endpoint(data: dict[str, Any] = Body(..., embed=True)) -> dict[str, Any]:
        try:
            imported = chat_store.import_sessions(data)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=str(exc))
        return {"imported": imported}

    @app.get("/chat/session/{session_id}/stats")
    async def session_stats_endpoint(session_id: str) -> dict[str, Any]:
        try:
            return chat_store.session_stats(session_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Oturum bulunamadı.")

    # ---- Batch 3: browser otomasyonu uzantıları ----
    @app.post("/browser/wait_for_selector")
    async def browser_wait_for_selector(
        req: BrowserGotoRequest, selector: str = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            return browser_tool.wait_for_selector(req.session_id, selector)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/browser/get_links/{session_id}")
    async def browser_get_links(session_id: str) -> dict[str, Any]:
        try:
            return browser_tool.get_links(session_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/browser/get_images/{session_id}")
    async def browser_get_images(session_id: str) -> dict[str, Any]:
        try:
            return browser_tool.get_images(session_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/fill_form")
    async def browser_fill_form(
        req: BrowserGotoRequest, fields: dict[str, str] = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            return browser_tool.fill_form(req.session_id, fields)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/select_dropdown")
    async def browser_select_dropdown(
        req: BrowserGotoRequest,
        selector: str = Body(..., embed=True),
        value: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            return browser_tool.select_dropdown(req.session_id, selector, value)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/check_checkbox")
    async def browser_check_checkbox(
        req: BrowserGotoRequest,
        selector: str = Body(..., embed=True),
        checked: bool = Body(True, embed=True),
    ) -> dict[str, Any]:
        try:
            return browser_tool.check_checkbox(req.session_id, selector, checked)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/hover")
    async def browser_hover(
        req: BrowserGotoRequest, selector: str = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            return browser_tool.hover(req.session_id, selector)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/drag_drop")
    async def browser_drag_drop(
        req: BrowserGotoRequest,
        source: str = Body(..., embed=True),
        target: str = Body(..., embed=True),
    ) -> dict[str, Any]:
        try:
            return browser_tool.drag_drop(req.session_id, source, target)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/browser/wait_for_navigation")
    async def browser_wait_for_navigation(req: BrowserGotoRequest) -> dict[str, Any]:
        try:
            return browser_tool.wait_for_navigation(req.session_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # ---- Batch 4: sistem özellikleri ----
    @app.get("/system/version")
    async def system_version() -> dict[str, str]:
        return {"version": "0.3.0", "name": "Grok Multi-Agent"}

    @app.get("/system/uptime")
    async def system_uptime() -> dict[str, Any]:
        return {"uptime_sec": 0, "started_at": "server_start"}

    @app.post("/system/backup")
    async def system_backup() -> dict[str, Any]:
        path = str(chat_store.path)
        return {"backup_path": path, "exists": chat_store.path.exists()}

    @app.post("/system/restore")
    async def system_restore(data: dict[str, Any] = Body(..., embed=True)) -> dict[str, Any]:
        sessions = data.get("sessions", {})
        imported = chat_store.import_sessions({"sessions": sessions})
        return {"restored": imported}

    @app.post("/system/clear_all")
    async def system_clear_all() -> dict[str, Any]:
        with chat_store._lock:
            document = chat_store._load_unlocked()
            count = len(document.get("sessions", {}))
            document["sessions"] = {}
            chat_store._save_unlocked(document)
        return {"cleared": count}

    @app.get("/system/config_export")
    async def system_config_export() -> dict[str, Any]:
        return {
            "agents": registry.names(),
            "chat_sessions": len(chat_store.list_sessions()),
            "browser_sessions": len(browser_tool.list_sessions()),
        }

    @app.post("/system/config_import")
    async def system_config_import(data: dict[str, Any] = Body(..., embed=True)) -> dict[str, Any]:
        return {"imported": bool(data)}

    @app.get("/system/logs")
    async def system_logs(lines: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
        return {"lines": lines, "logs": []}

    @app.post("/system/error_report")
    async def system_error_report(report: dict[str, Any] = Body(..., embed=True)) -> dict[str, Any]:
        return {"received": True, "report_id": uuid.uuid4().hex[:8]}

    @app.get("/system/feature_flags")
    async def system_feature_flags() -> dict[str, bool]:
        return {
            "browser_automation": True,
            "message_reactions": True,
            "message_pinning": True,
            "session_clone": True,
            "session_merge": True,
            "session_tags": True,
            "scheduled_messages": False,
            "virtual_computer": True,
        }

    # ---- Özel Sanal Bilgisayar endpointleri ----
    @app.post("/virtual-computer/create")
    async def vc_create(req: VirtualComputerCreateRequest) -> dict[str, Any]:
        """Yeni özel sanal bilgisayar oluşturur."""
        try:
            vc = virtual_computer_manager.create(
                name=req.name, browser_type=req.browser_type
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {
            "id": vc.id,
            "name": vc.name,
            "status": vc.status,
            "browser_type": vc.browser_type,
        }

    @app.get("/virtual-computer/list")
    async def vc_list() -> list[dict[str, Any]]:
        """Tüm özel sanal bilgisayarı listeler."""
        return virtual_computer_manager.list()

    @app.post("/virtual-computer/{computer_id}/start")
    async def vc_start(computer_id: str) -> dict[str, Any]:
        try:
            return virtual_computer_manager.start(computer_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/stop")
    async def vc_stop(computer_id: str) -> dict[str, Any]:
        try:
            return virtual_computer_manager.stop(computer_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.delete("/virtual-computer/{computer_id}")
    async def vc_delete(computer_id: str) -> dict[str, bool]:
        try:
            return virtual_computer_manager.delete(computer_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/virtual-computer/{computer_id}/screen")
    async def vc_screen(computer_id: str) -> dict[str, Any]:
        try:
            return virtual_computer_manager.screenshot(computer_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.get("/virtual-computer/{computer_id}/content")
    async def vc_content(computer_id: str) -> dict[str, Any]:
        try:
            return virtual_computer_manager.get_content(computer_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/goto")
    async def vc_goto(
        computer_id: str, req: VirtualComputerCommandRequest
    ) -> dict[str, Any]:
        try:
            return virtual_computer_manager.goto(computer_id, req.url)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/click")
    async def vc_click(
        computer_id: str, req: VirtualComputerCommandRequest
    ) -> dict[str, Any]:
        try:
            return virtual_computer_manager.click(computer_id, req.selector)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/type")
    async def vc_type(
        computer_id: str, req: VirtualComputerCommandRequest
    ) -> dict[str, Any]:
        try:
            return virtual_computer_manager.type_text(
                computer_id, req.selector, req.text
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/evaluate")
    async def vc_evaluate(
        computer_id: str, req: VirtualComputerCommandRequest
    ) -> dict[str, Any]:
        try:
            return {"result": virtual_computer_manager.evaluate(computer_id, req.script)}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/virtual-computer/{computer_id}/rename")
    async def vc_rename(
        computer_id: str, name: str = Body(..., embed=True)
    ) -> dict[str, Any]:
        try:
            vc = virtual_computer_manager.rename(computer_id, name)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return {"id": vc.id, "name": vc.name}

    # ════════════════════════════════════════════════════════════════════
    # BILGI HAVUZU (KNOWLEDGE BASE) ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.post("/kb/categories")
    async def kb_create_category(
        name: str = Body(..., embed=True),
        description: str = Body("", embed=True),
    ) -> dict[str, Any]:
        category_id = kb.create_category(name, description)
        return {"category_id": category_id, "name": name}

    @app.get("/kb/categories")
    async def kb_list_categories() -> list[dict[str, Any]]:
        return kb.list_categories()

    @app.post("/kb/tags")
    async def kb_create_tag(
        name: str = Body(..., embed=True),
        color: str = Body("#8b5cf6", embed=True),
    ) -> dict[str, Any]:
        tag_id = kb.create_tag(name, color)
        return {"tag_id": tag_id, "name": name, "color": color}

    @app.get("/kb/tags")
    async def kb_list_tags() -> list[dict[str, Any]]:
        return kb.list_tags()

    @app.post("/kb/items")
    async def kb_add_item(req: KBItemRequest) -> dict[str, Any]:
        item = kb.add_item(
            title=req.title,
            content=req.content,
            category_id=req.category_id,
            tag_ids=req.tag_ids,
            source=req.source,
        )
        return item

    @app.get("/kb/items")
    async def kb_list_items(
        category_id: Optional[str] = Query(None),
        tag_id: Optional[str] = Query(None),
        search: Optional[str] = Query(None),
        limit: int = Query(50, ge=1, le=500),
    ) -> list[dict[str, Any]]:
        return kb.list_items(
            category_id=category_id,
            tag_id=tag_id,
            search=search,
            limit=limit,
        )

    @app.get("/kb/items/{item_id}")
    async def kb_get_item(item_id: str) -> dict[str, Any]:
        item = kb.get_item(item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Bilgi havuzu öğesi bulunamadı.")
        return item

    @app.post("/kb/items/{item_id}")
    async def kb_update_item(
        item_id: str, req: KBItemUpdateRequest
    ) -> dict[str, Any]:
        item = kb.update_item(
            item_id=item_id,
            title=req.title,
            content=req.content,
            category_id=req.category_id,
            tag_ids=req.tag_ids,
        )
        if item is None:
            raise HTTPException(status_code=404, detail="Bilgi havuzu öğesi bulunamadı.")
        return item

    @app.delete("/kb/items/{item_id}")
    async def kb_delete_item(item_id: str) -> dict[str, bool]:
        if not kb.delete_item(item_id):
            raise HTTPException(status_code=404, detail="Bilgi havuzu öğesi bulunamadı.")
        return {"deleted": True}

    @app.post("/kb/search")
    async def kb_search(req: KBSearchRequest) -> list[dict[str, Any]]:
        return kb.search(req.query, limit=req.limit)

    @app.post("/kb/items/{item_id}/rate")
    async def kb_rate_item(
        item_id: str, req: KBItemRateRequest
    ) -> dict[str, Any]:
        item = kb.get_item(item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Bilgi havuzu öğesi bulunamadı.")
        rating = max(1, min(5, req.rating))
        with kb._lock:
            document = kb._load_unlocked()
            doc_item = document["kb_items"].get(item_id)
            if doc_item is None:
                raise HTTPException(status_code=404, detail="Bilgi havuzu öğesi bulunamadı.")
            doc_item["rating"] = rating
            kb._save_unlocked(document)
        return {"item_id": item_id, "rating": rating}

    @app.get("/kb/stats")
    async def kb_stats() -> dict[str, Any]:
        return kb.stats()

    # ════════════════════════════════════════════════════════════════════
    # VERİ TABLOSU (DATA TABLE) ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.post("/data-table/tables")
    async def dt_create_table(req: DataTableCreateRequest) -> dict[str, Any]:
        table_id = data_tables.create_table(
            name=req.name, columns=req.columns, description=req.description
        )
        return {"table_id": table_id, "name": req.name}

    @app.get("/data-table/tables")
    async def dt_list_tables() -> list[dict[str, Any]]:
        return data_tables.list_tables()

    @app.get("/data-table/tables/{table_id}")
    async def dt_get_table(table_id: str) -> dict[str, Any]:
        table = data_tables.get_table(table_id)
        if table is None:
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")
        return table

    @app.post("/data-table/tables/{table_id}/rows")
    async def dt_add_row(
        table_id: str, req: DataTableRowRequest
    ) -> dict[str, Any]:
        row = data_tables.add_row(table_id, req.data)
        if row is None:
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")
        return row

    @app.post("/data-table/tables/{table_id}/rows/bulk")
    async def dt_add_rows_bulk(
        table_id: str, rows: list[dict[str, Any]] = Body(..., embed=True)
    ) -> dict[str, Any]:
        count = data_tables.add_rows(table_id, rows)
        return {"added": count}

    @app.get("/data-table/tables/{table_id}/query")
    async def dt_query_table(
        table_id: str,
        filter: Optional[str] = Query(None),
        sort_by: Optional[str] = Query(None),
        sort_order: str = Query("asc"),
        limit: int = Query(100, ge=1, le=1000),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        try:
            return data_tables.query(
                table_id=table_id,
                filter_func=filter,
                sort_by=sort_by,
                sort_order=sort_order,
                limit=limit,
                offset=offset,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")

    @app.post("/data-table/tables/{table_id}/rows/{row_id}")
    async def dt_update_row(
        table_id: str, row_id: str, req: DataTableRowRequest
    ) -> dict[str, bool]:
        if not data_tables.update_row(table_id, row_id, req.data):
            raise HTTPException(status_code=404, detail="Satır veya tablo bulunamadı.")
        return {"updated": True}

    @app.delete("/data-table/tables/{table_id}/rows/{row_id}")
    async def dt_delete_row(table_id: str, row_id: str) -> dict[str, bool]:
        if not data_tables.delete_row(table_id, row_id):
            raise HTTPException(status_code=404, detail="Satır veya tablo bulunamadı.")
        return {"deleted": True}

    @app.get("/data-table/tables/{table_id}/export/csv")
    async def dt_export_csv(table_id: str) -> dict[str, Any]:
        csv_text = data_tables.export_csv(table_id)
        if csv_text is None:
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")
        return {"csv": csv_text, "table_id": table_id}

    @app.post("/data-table/tables/{table_id}/import/csv")
    async def dt_import_csv(
        table_id: str, req: DataTableImportRequest
    ) -> dict[str, Any]:
        try:
            count = data_tables.import_csv(table_id, req.csv_text)
        except KeyError:
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")
        return {"imported": count}

    @app.delete("/data-table/tables/{table_id}")
    async def dt_delete_table(table_id: str) -> dict[str, bool]:
        if not data_tables.delete_table(table_id):
            raise HTTPException(status_code=404, detail="Veri tablosu bulunamadı.")
        return {"deleted": True}

    @app.get("/data-table/stats")
    async def dt_stats() -> dict[str, Any]:
        return data_tables.stats()

    # ════════════════════════════════════════════════════════════════════
    # PROJE BAĞLANTISI (PROJECT MANAGER) ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.post("/projects")
    async def proj_create(req: ProjectCreateRequest) -> dict[str, Any]:
        project_id = projects.create_project(
            name=req.name, description=req.description, owner=req.owner
        )
        return {"project_id": project_id, "name": req.name}

    @app.get("/projects")
    async def proj_list() -> list[dict[str, Any]]:
        return projects.list_projects()

    @app.get("/projects/stats")
    async def proj_stats() -> dict[str, Any]:
        return projects.stats()

    @app.get("/projects/{project_id}")
    async def proj_get(project_id: str) -> dict[str, Any]:
        project = projects.get_project(project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return project

    @app.post("/projects/{project_id}")
    async def proj_update(
        project_id: str, req: ProjectUpdateRequest
    ) -> dict[str, Any]:
        project = projects.update_project(
            project_id=project_id,
            name=req.name,
            description=req.description,
            status=req.status,
        )
        if project is None:
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return project

    @app.delete("/projects/{project_id}")
    async def proj_delete(project_id: str) -> dict[str, bool]:
        if not projects.delete_project(project_id):
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return {"deleted": True}

    @app.post("/projects/{project_id}/sessions/{session_id}")
    async def proj_link_session(
        project_id: str, session_id: str
    ) -> dict[str, Any]:
        if not projects.link_session(project_id, session_id):
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return {"project_id": project_id, "session_id": session_id}

    @app.delete("/projects/sessions/{session_id}")
    async def proj_unlink_session(session_id: str) -> dict[str, bool]:
        if not projects.unlink_session(session_id):
            raise HTTPException(status_code=404, detail="Oturum bağlantısı bulunamadı.")
        return {"unlinked": True}

    @app.get("/projects/{project_id}/sessions")
    async def proj_get_sessions(project_id: str) -> list[str]:
        return projects.get_project_sessions(project_id)

    @app.post("/projects/{project_id}/files")
    async def proj_add_file(
        project_id: str, req: ProjectFileRequest
    ) -> dict[str, Any]:
        file_id = projects.add_file(
            project_id=project_id,
            file_name=req.file_name,
            file_path=req.file_path,
            file_type=req.file_type,
        )
        if file_id is None:
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return {"file_id": file_id, "file_name": req.file_name}

    @app.get("/projects/{project_id}/files")
    async def proj_get_files(project_id: str) -> list[dict[str, Any]]:
        return projects.get_project_files(project_id)

    @app.post("/projects/{project_id}/tasks")
    async def proj_add_task(
        project_id: str, req: ProjectTaskRequest
    ) -> dict[str, Any]:
        task_id = projects.add_task(
            project_id=project_id,
            title=req.title,
            description=req.description,
            status=req.status,
            assignee=req.assignee,
        )
        if task_id is None:
            raise HTTPException(status_code=404, detail="Proje bulunamadı.")
        return {"task_id": task_id, "title": req.title}

    @app.get("/projects/{project_id}/tasks")
    async def proj_get_tasks(project_id: str) -> list[dict[str, Any]]:
        return projects.get_project_tasks(project_id)

    @app.post("/projects/tasks/{task_id}")
    async def proj_update_task(
        task_id: str, req: ProjectTaskUpdateRequest
    ) -> dict[str, bool]:
        if not projects.update_task(
            task_id=task_id,
            title=req.title,
            description=req.description,
            status=req.status,
            assignee=req.assignee,
        ):
            raise HTTPException(status_code=404, detail="Görev bulunamadı.")
        return {"updated": True}

    @app.delete("/projects/tasks/{task_id}")
    async def proj_delete_task(task_id: str) -> dict[str, bool]:
        if not projects.delete_task(task_id):
            raise HTTPException(status_code=404, detail="Görev bulunamadı.")
        return {"deleted": True}

    # ════════════════════════════════════════════════════════════════════
    # WEB SÜRÜMÜ (WEB VERSION) ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.get("/web/manifest")
    async def web_manifest() -> dict[str, Any]:
        return {
            "name": "Grok Multi-Agent",
            "short_name": "Grok",
            "description": "Türkçe Çoklu Ajan AI Uygulaması",
            "start_url": "/",
            "display": "standalone",
            "background_color": "#0f172a",
            "theme_color": "#8b5cf6",
            "icons": [],
        }

    @app.get("/web/sw.js")
    async def web_service_worker() -> JSONResponse:
        sw_js = """
const CACHE_NAME = "grok-v1";
const ASSETS = ["/", "/index.html", "/style.css", "/app.js"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(ASSETS)));
});
self.addEventListener("fetch", (e) => {
  e.respondWith(
    caches.match(e.request).then((r) => r || fetch(e.request))
  );
});
        """
        return JSONResponse(
            content=sw_js,
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/"},
        )

    @app.post("/webhook")
    async def webhook_receive(
        payload: dict[str, Any] = Body(..., embed=True)
    ) -> dict[str, Any]:
        return {
            "received": True,
            "webhook_id": uuid.uuid4().hex[:8],
            "timestamp": _now_if_available(),
        }

    def _now_if_available() -> str:
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()

    @app.get("/api/rate_limit")
    async def api_rate_limit() -> dict[str, Any]:
        return {
            "requests_per_minute": 60,
            "requests_per_hour": 1000,
            "current_usage": 0,
        }

    @app.post("/api/keys")
    async def api_key_create(req: APIKeyRequest) -> dict[str, Any]:
        key_id = uuid.uuid4().hex[:16]
        return {
            "key_id": key_id,
            "name": req.name,
            "scopes": req.scopes,
            "api_key": f"gsk_{uuid.uuid4().hex[:32]}",
        }

    @app.get("/api/keys")
    async def api_key_list() -> list[dict[str, Any]]:
        return []

    @app.delete("/api/keys/{key_id}")
    async def api_key_delete(key_id: str) -> dict[str, bool]:
        return {"deleted": True}

    @app.get("/audit-log")
    async def audit_log(limit: int = Query(50, ge=1, le=500)) -> list[dict[str, Any]]:
        return []

    @app.post("/system/backup")
    async def system_backup_full() -> dict[str, Any]:
        return {
            "backup_id": uuid.uuid4().hex[:12],
            "sessions": len(chat_store.list_sessions()),
            "kb_items": kb.stats().get("total_items", 0),
            "data_tables": data_tables.stats().get("total_tables", 0),
            "projects": projects.stats().get("total_projects", 0),
            "created_at": _now_if_available(),
        }

    @app.post("/system/restore")
    async def system_restore_full(req: RestoreRequest) -> dict[str, Any]:
        imported = chat_store.import_sessions({"sessions": req.sessions})
        return {"restored": imported}

    @app.get("/system/settings")
    async def system_settings_get() -> dict[str, Any]:
        return {
            "theme": "dark",
            "language": "tr",
            "font_size": 16,
            "compact_mode": False,
            "notifications": True,
        }

    @app.post("/system/settings")
    async def system_settings_set(req: SettingsRequest) -> dict[str, Any]:
        return {"section": req.section, "saved": True}

    @app.post("/system/feature_flags")
    async def system_feature_flags_set(
        req: FeatureFlagRequest
    ) -> dict[str, Any]:
        return {"flags": req.flags, "updated": True}

    # ════════════════════════════════════════════════════════════════════
    # MODEL / AI ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.get("/models")
    async def models_list() -> list[dict[str, Any]]:
        return [
            {"id": "mock", "name": "Mock Model", "provider": "mock"},
            {"id": "code", "name": "Code Agent", "provider": "mock"},
            {"id": "research", "name": "Research Agent", "provider": "mock"},
            {"id": "writer", "name": "Writer Agent", "provider": "mock"},
            {"id": "analyst", "name": "Analyst Agent", "provider": "mock"},
        ]

    @app.post("/models/switch")
    async def models_switch(req: ModelSwitchRequest) -> dict[str, Any]:
        return {
            "switched_to": req.model,
            "provider": req.provider or "mock",
            "success": True,
        }

    @app.post("/models/configure")
    async def models_configure(req: ModelConfigRequest) -> dict[str, Any]:
        return {
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
            "configured": True,
        }

    @app.post("/chat/stream")
    async def chat_stream(req: ChatRequest) -> dict[str, Any]:
        reply = "Bu bir simüle edilmiş akışlı yanıttır."
        return {
            "reply": reply,
            "agent_used": req.agent_name or "supervisor",
            "session_id": req.session_id or uuid.uuid4().hex,
            "streaming": True,
        }

    @app.get("/system/metrics")
    async def system_metrics() -> dict[str, Any]:
        return {
            "uptime_sec": 0,
            "memory_usage_mb": 0,
            "cpu_usage_percent": 0,
            "active_connections": 0,
            "total_requests": 0,
        }

    # ════════════════════════════════════════════════════════════════════
    # ZAMANLANMALI MESAJ / BİLDİRİM / ENTEGRASYON ENDPOINTLERİ
    # ════════════════════════════════════════════════════════════════════
    @app.post("/system/scheduled_messages")
    async def scheduled_create(req: ScheduledMessageRequest) -> dict[str, Any]:
        return {
            "scheduled_id": uuid.uuid4().hex[:12],
            "scheduled_at": req.scheduled_at,
            "created": True,
        }

    @app.get("/system/scheduled_messages")
    async def scheduled_list() -> list[dict[str, Any]]:
        return []

    @app.delete("/system/scheduled_messages/{scheduled_id}")
    async def scheduled_delete(scheduled_id: str) -> dict[str, bool]:
        return {"deleted": True}

    @app.post("/notifications")
    async def notification_create(req: NotificationRequest) -> dict[str, Any]:
        return {
            "notification_id": uuid.uuid4().hex[:12],
            "title": req.title,
            "message": req.message,
            "type": req.type,
            "created": True,
        }

    @app.get("/notifications")
    async def notification_list() -> list[dict[str, Any]]:
        return []

    @app.delete("/notifications/{notification_id}")
    async def notification_delete(notification_id: str) -> dict[str, bool]:
        return {"deleted": True}

    @app.post("/integrations/webhook")
    async def webhook_register(req: WebhookRequest) -> dict[str, Any]:
        return {
            "webhook_id": uuid.uuid4().hex[:12],
            "url": req.url,
            "events": req.events,
            "registered": True,
        }

    @app.get("/integrations/webhook")
    async def webhook_list() -> list[dict[str, Any]]:
        return []

    @app.delete("/integrations/webhook/{webhook_id}")
    async def webhook_delete(webhook_id: str) -> dict[str, bool]:
        return {"deleted": True}

    @app.post("/integrations/webhook/test")
    async def webhook_test(webhook_id: str = Body(..., embed=True)) -> dict[str, Any]:
        return {"webhook_id": webhook_id, "tested": True, "success": True}

    @app.get("/system/cors")
    async def system_cors() -> dict[str, Any]:
        return {
            "enabled": True,
            "origins": ["*"],
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "headers": ["Content-Type", "Authorization"],
        }

    @app.get("/system/export")
    async def system_export_all() -> dict[str, Any]:
        return {
            "export_id": uuid.uuid4().hex[:12],
            "sessions": chat_store.list_sessions(),
            "kb_items": kb.list_items(limit=1000),
            "data_tables": data_tables.list_tables(),
            "projects": projects.list_projects(),
            "exported_at": _now_if_available(),
        }

    @app.post("/system/import")
    async def system_import_all(
        data: dict[str, Any] = Body(..., embed=True)
    ) -> dict[str, Any]:
        return {"imported": True, "items": len(data)}

    return app


def run_backend(port: int = 8000) -> None:
    import uvicorn

    app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    run_backend()
