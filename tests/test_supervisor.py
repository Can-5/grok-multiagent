"""Tests for SupervisorAgent routing."""

from supervisor import SupervisorAgent


def test_route_code_keywords():
    sup = SupervisorAgent()
    assert sup.route("bu kodu debug et") == "code"
    assert sup.route("python fonksiyon yaz") == "code"


def test_route_research_keywords():
    sup = SupervisorAgent()
    assert sup.route("web üzerinde araştır") == "research"


def test_route_writer_keywords():
    sup = SupervisorAgent()
    assert sup.route("bir makale yaz") == "writer"


def test_route_analyst_keywords():
    sup = SupervisorAgent()
    assert sup.route("veriyi analiz et") == "analyst"


def test_route_unknown_returns_clarify():
    sup = SupervisorAgent()
    assert sup.route("merhaba nasılsın") == "clarify"


def test_call_model_clarify_message():
    sup = SupervisorAgent()
    result = sup._call_model([{"role": "user", "content": "merhaba"}])
    assert "netleştirebilir" in result
