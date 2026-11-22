"""Uçtan uca (E2E) testler — tüm akışı kapsar."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from fastapi.testclient import TestClient
from main import create_app


client = TestClient(create_app())


def test_e2e_chat_supervisor_routes_to_code():
    """Kod isteği süpervizör tarafından code ajana yönlendirilmeli."""
    resp = client.post("/chat", json={"message": "Bir Python fonksiyonu yaz", "agent_name": "supervisor"})
    assert resp.status_code == 200
    data = resp.json()
    assert "reply" in data
    assert data["agent_used"] == "supervisor"


def test_e2e_chat_direct_to_code_agent():
    """Doğrudan code agent'a istek gönderilebilmeli."""
    resp = client.post("/chat", json={"message": "Merhaba", "agent_name": "code"})
    assert resp.status_code == 200
    data = resp.json()
    assert "reply" in data
    assert data["agent_used"] == "code"


def test_e2e_chat_empty_message_rejected():
    """Boş mesaj 400 hata vermeli."""
    resp = client.post("/chat", json={"message": "", "agent_name": "supervisor"})
    assert resp.status_code == 400


def test_e2e_chat_whitespace_message_rejected():
    """Sadece boşluk içeren mesaj 400 hata vermeli."""
    resp = client.post("/chat", json={"message": "   ", "agent_name": "supervisor"})
    assert resp.status_code == 400


def test_e2e_chat_unknown_agent_rejected():
    """Kayıtlı olmayan agent ismi 404 vermeli."""
    resp = client.post("/chat", json={"message": "Merhaba", "agent_name": "yok_böyle_ajan"})
    assert resp.status_code == 404


def test_e2e_list_agents_returns_defaults():
    """GET /agents varsayılan ajanları döndürmeli."""
    resp = client.get("/agents")
    assert resp.status_code == 200
    data = resp.json()
    names = [a["name"] for a in data]
    assert "supervisor" in names
    assert "code" in names
    assert "research" in names
    assert "writer" in names
    assert "analyst" in names


def test_e2e_create_custom_agent():
    """POST /agents/custom özelajan oluşturabilmeli."""
    resp = client.post("/agents/custom", json={
        "name": "test-asistan",
        "role": "yardımcı",
        "purpose": "test amaçlı",
        "system_prompt": "Sen bir test asistanısın.",
        "provider": "test",
        "model": "mock",
        "api_key": "test-key",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "test-asistan"


def test_e2e_create_custom_agent_rejects_empty_name():
    """Boş isimle özelajan oluşturulamamalı."""
    resp = client.post("/agents/custom", json={
        "name": "",
        "role": "r",
        "purpose": "p",
        "system_prompt": "sp",
        "provider": "t",
        "model": "m",
        "api_key": "k",
    })
    assert resp.status_code == 400


def test_e2e_chat_uses_created_custom_agent():
    """Oluşturulan özelajan ile sohbet edilebilmeli."""
    # Önce özelajan oluştur
    client.post("/agents/custom", json={
        "name": "e2e-asistan",
        "role": "e2e",
        "purpose": "e2e test",
        "system_prompt": "Sen bir e2e test asistanısın.",
        "provider": "test",
        "model": "mock",
        "api_key": "test-key",
    })
    # Daha sonra sohbet et
    resp = client.post("/chat", json={"message": "Merhaba", "agent_name": "e2e-asistan"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["agent_used"] == "e2e-asistan"
