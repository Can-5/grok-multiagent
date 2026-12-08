"""Grok Multi-Agent Python Backend.

FastAPI application that exposes chat and agent management endpoints
for the Tauri desktop frontend.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from base_agent import BaseAgent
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

    return app


def run_backend(port: int = 8000) -> None:
    import uvicorn

    app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    run_backend()
