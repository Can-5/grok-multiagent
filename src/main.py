"""FastAPI backend for Grok-like multi-agent app."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent_factory import AgentFactory
from agent_registry import AgentRegistry
from base_agent import BaseAgent
from chat_history import ChatHistory
from file_upload import upload_manager

app = FastAPI(title="Grok-like Multi-Agent AI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

registry = AgentRegistry()
AgentFactory.register_defaults(registry)
history = ChatHistory()


class ChatRequest(BaseModel):
    message: str
    agent_name: str = "supervisor"
    session_id: str | None = None
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None


class ChatResponse(BaseModel):
    response: str
    agent_used: str
    session_id: str


@app.get("/agents")
def list_agents() -> list[dict[str, Any]]:
    return registry.list()


@app.post("/agents/custom")
def create_custom_agent(
    name: str | None = Form(None),
    role: str | None = Form(None),
    system_prompt: str | None = Form(None),
    provider: str | None = Form(None),
    api_key: str | None = Form(None),
    base_url: str | None = Form(None),
    model: str | None = Form(None),
) -> dict[str, Any]:
    if not name or not name.strip():
        raise HTTPException(status_code=400, detail="Agent ismi boş olamaz.")
    if not role or not role.strip():
        raise HTTPException(status_code=400, detail="Agent rolü boş olamaz.")
    if not system_prompt or not system_prompt.strip():
        raise HTTPException(status_code=400, detail="Agent sistem talimatı boş olamaz.")
    try:
        agent = AgentFactory.create(
            name=name.strip(),
            role=role.strip(),
            system_prompt=system_prompt.strip(),
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            model=model,
            agent_type="custom",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    registry.register(agent)
    return agent.to_dict()


@app.post("/chat")
def chat(req: ChatRequest) -> ChatResponse:
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Mesaj boş olamaz.")
    agent = registry.get(req.agent_name)
    if agent is None:
        raise HTTPException(status_code=404, detail=f"Ajan bulunamadı: {req.agent_name}")
    # Allow per-request provider override
    if req.provider or req.api_key or req.model:
        agent = BaseAgent(
            name=agent.name,
            role=agent.role,
            system_prompt=agent.system_prompt,
            provider=req.provider or agent.provider,
            api_key=req.api_key or agent.api_key,
            model=req.model or agent.model,
        )
    session_id = req.session_id or str(uuid.uuid4())
    existing = history.load_session(session_id)
    response = agent.run(req.message, history=existing)
    history.append_message(session_id, {"role": "user", "content": req.message})
    history.append_message(
        session_id,
        {
            "role": "assistant",
            "content": response,
            "agent": agent.name,
        },
    )
    return ChatResponse(
        response=response, agent_used=agent.name, session_id=session_id
    )


@app.get("/chat/sessions")
def list_sessions() -> list[str]:
    return history.list_sessions()


@app.get("/chat/history/{session_id}")
def get_history(session_id: str) -> list[dict[str, str]]:
    return history.load_session(session_id)


@app.post("/chat/history/{session_id}")
def save_history(session_id: str, messages: list[dict[str, str]]) -> dict[str, str]:
    history.save_session(session_id, messages)
    return {"status": "ok"}


@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    session_id: str | None = Form(None),
) -> dict[str, Any]:
    contents = await file.read()
    try:
        path = upload_manager.save(contents, file.filename or "upload")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    text = upload_manager.extract_text(path)
    analysis = upload_manager.analyze(text)
    result = {
        "filename": file.filename,
        "saved_path": path,
        "analysis": analysis,
        "text_preview": text[:500],
    }
    if session_id:
        history.append_message(
            session_id,
            {
                "role": "user",
                "content": f"[Dosya yüklendi: {file.filename}]\n{analysis}",
            },
        )
    return result
