"""Grok Multi-Agent Python Backend.

FastAPI application that exposes chat and agent management endpoints
for the Tauri desktop frontend.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    message: str
    agent_name: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    agent_used: str


class AgentInfo(BaseModel):
    name: str
    agent_type: str


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    app = FastAPI(title="Grok Multi-Agent Backend", version="0.1.0")

    @app.get("/agents", response_model=List[AgentInfo])
    async def list_agents() -> List[AgentInfo]:
        return [
            AgentInfo(name="supervisor", agent_type="SupervisorAgent"),
        ]

    @app.post("/chat", response_model=ChatResponse)
    async def chat(req: ChatRequest) -> ChatResponse:
        if not req.message or not req.message.strip():
            raise HTTPException(status_code=400, detail="Mesaj boş olamaz.")
        return ChatResponse(
            reply=f"Alındı: {req.message.strip()}",
            agent_used=req.agent_name or "supervisor",
        )

    return app


def run_backend(port: int = 8000) -> None:
    import uvicorn

    app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    run_backend()
