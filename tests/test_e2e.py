"""End-to-end tests for FastAPI backend."""

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_list_agents_returns_five():
    resp = client.get("/agents")
    assert resp.status_code == 200
    agents = resp.json()
    names = {a["name"] for a in agents}
    assert {"code", "research", "writer", "analyst", "supervisor"} <= names


def test_chat_empty_message_rejected():
    resp = client.post("/chat", json={"message": "", "agent_name": "code"})
    assert resp.status_code == 400


def test_chat_unknown_agent_rejected():
    resp = client.post("/chat", json={"message": "merhaba", "agent_name": "yok"})
    assert resp.status_code == 404


def test_chat_supervisor_routes_to_code():
    resp = client.post(
        "/chat",
        json={"message": "bu kodu debug et", "agent_name": "supervisor"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["agent_used"] == "supervisor"
    assert "session_id" in data


def test_chat_code_agent():
    resp = client.post(
        "/chat",
        json={"message": "merhaba", "agent_name": "code"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["agent_used"] == "code"


def test_chat_history_session():
    # create a session
    resp = client.post(
        "/chat", json={"message": "merhaba", "agent_name": "code"}
    )
    sid = resp.json()["session_id"]
    hist = client.get(f"/chat/history/{sid}")
    assert hist.status_code == 200
    assert len(hist.json()) >= 1


def test_list_sessions():
    resp = client.get("/chat/sessions")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_create_custom_agent():
    resp = client.post(
        "/agents/custom",
        data={
            "name": "testagent",
            "role": "test",
            "system_prompt": "Sen bir test agentsin.",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "testagent"


def test_create_custom_agent_empty_name_rejected():
    resp = client.post(
        "/agents/custom",
        data={"name": "", "role": "test", "system_prompt": "p"},
    )
    assert resp.status_code == 400


def test_upload_file():
    resp = client.post(
        "/upload",
        files={
            "file": (
                "deneme.txt",
                "merhaba dosya içeriği".encode("utf-8"),
                "text/plain",
            )
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "deneme.txt"
    assert "analysis" in data


def test_upload_rejects_exe():
    resp = client.post(
        "/upload",
        files={"file": ("evil.exe", b"binary", "application/octet-stream")},
    )
    assert resp.status_code == 400
