"""Grok Multi-Agent Python Backend.

FastAPI application that exposes chat and agent management endpoints
for the Tauri desktop frontend.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from base_agent import BaseAgent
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


class ChatResponse(BaseModel):
    reply: str
    agent_used: str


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


def create_app() -> FastAPI:
    app = FastAPI(title="Grok Multi-Agent Backend", version="0.1.0")

    @app.get("/agents", response_model=List[AgentInfo])
    async def list_agents() -> List[AgentInfo]:
        agents: List[AgentInfo] = []
        for name in registry.names():
            agent = registry.get(name)
            agents.append(AgentInfo(name=name, agent_type=type(agent).__name__))
        return agents

    @app.post("/chat", response_model=ChatResponse)
    async def chat(req: ChatRequest) -> ChatResponse:
        if not req.message or not req.message.strip():
            raise HTTPException(status_code=400, detail="Mesaj boş olamaz.")

        agent_name = req.agent_name or "supervisor"

        # Süpervizör otomatik yönlendirme yapıyorsa, önce rotayı belirle
        if agent_name == "supervisor":
            sup = registry.get("supervisor")
            routed_name, reasoning = sup.route(req.message.strip(), dict())
            # Yönlendirilen ajan kayıtlıysa onu kullan, değilse süpervizör yanıtını ver
            target = registry.get(routed_name)
            if target is not None:
                reply = target.run(req.message.strip(), [])
                return ChatResponse(reply=reply, agent_used=routed_name)
            # Kayıtlı değilse süpervizör yönlendirme yanıtı
            return ChatResponse(reply=reasoning, agent_used="supervisor")

        agent = registry.get(agent_name)
        if agent is None:
            raise HTTPException(
                status_code=404,
                detail=f"Ajan bulunamadı: {agent_name}",
            )

        reply = agent.run(req.message.strip(), [])
        return ChatResponse(reply=reply, agent_used=agent_name)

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
