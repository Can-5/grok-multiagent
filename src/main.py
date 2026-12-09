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
from agent_registry import AgentRegistry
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

    return app


def run_backend(port: int = 8000) -> None:
    import uvicorn

    app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    run_backend()
