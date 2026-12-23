"""Chat tests: context builder, prompt, route, errors. No Bedrock, no network."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from shopping_agent import texts
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.web import chat
from shopping_agent.web.app import create_app
from shopping_agent.web.chat import ChatAnswer, build_context


def _option(name, price, confirmed, original=False):
    return Option(
        name=name, is_original=original, price=price, store_name="Elkjøp",
        store_link="https://shop.example/p/1?token=SECRET", price_checked_at="2026-01-01 10:00",
        stock_status=None, delivery_info=None, pros=["quiet"], cons=["pricey"],
        why_consider=None, better_value=None, price_confirmed=confirmed,
    )


class FakeAgent:
    def __init__(self, answer=None, error=None):
        self.answer = answer or ChatAnswer(answer="Fake answer")
        self.error = error
        self.prompts = []
        self.kwargs = []

    def __call__(self, prompt, **kwargs):
        self.prompts.append(prompt)
        self.kwargs.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(structured_output=self.answer)


@pytest.fixture
def app(tmp_path):
    data = tmp_path / "data"
    settings = Settings(aws_region="eu-central-1", model_id="m", wishlist_path=data / "wishlist.json")
    return create_app(settings, data_dir=data)


@pytest.fixture
def seeded(app):
    state = app.state.app
    first = state.wishlist.add(name="Laptop", link="https://a.example", budget=10000)
    second = state.wishlist.add(name="Chair", link="https://b.example", budget=2000)
    result = ResearchResult(
        options=[_option("Laptop X", 9000, True, True), _option("Laptop Y", 7777, False)],
        shortfall_note="few", recommended_index=0, recommendation="Buy X.",
    )
    state.reports.save(SavedReport(item_id=first.id, created_at="2026-01-01 10:00",
                                   language="en", cut_short=False, result=result))
    state.purchases.add(second.id, "Chair Pro", "IKEA", 1500, "2026-01-02")
    return first, second


def _context(app, focus=None):
    s = app.state.app
    return build_context(s.wishlist.load(), s.reports.all(), s.purchases.all(), focus)


def test_context_items_confirmed_prices_purchases_focus(app, seeded):
    first, second = seeded
    text = _context(app, second.id)
    assert "Laptop" in text and "Chair" in text
    assert "9000 NOK (confirmed)" in text
    assert "7777" not in text and "price not confirmed" in text
    assert "Chair Pro" in text and "IKEA" in text and "2026-01-02" in text
    assert "SECRET" not in text and "https://shop.example/p/1" in text
    assert text.index("FOCUS") < text.index("Laptop")
    assert text.count("FOCUS") == 1
    assert len(text) <= 13000


def test_context_is_bounded(app):
    state = app.state.app
    for n in range(80):
        state.wishlist.add(name=f"Item {n} " + "x" * 90, link="https://a.example",
                           budget=100, requirements="r" * 500)
    assert len(_context(app)) <= 13000


def test_prompt_language_and_history_limit(app, seeded):
    agent = FakeAgent()
    app.state.chat_agent = agent
    client = TestClient(app)
    history = [{"role": "user", "content": f"msg{i:02d}"} for i in range(20)]
    r = client.post("/api/chat", json={"question": "hi?", "history": history})
    assert r.status_code == 200
    assert texts.LANGUAGE_INSTRUCTION in agent.prompts[0]
    assert "msg09" not in agent.prompts[0] and "msg10" in agent.prompts[0]
    assert agent.kwargs[0] == {"structured_output_model": ChatAnswer}
    client.put("/api/language", json={"language": "no"})
    client.post("/api/chat", json={"question": "hei?"})
    assert "Skriv all tekst på norsk" in agent.prompts[1]


def test_route_returns_answer_and_suggestion(app, seeded):
    first, _ = seeded
    app.state.chat_agent = FakeAgent(ChatAnswer(answer="Sure", suggest_research_item_id=first.id))
    r = TestClient(app).post("/api/chat", json={"question": "update prices", "item_id": first.id})
    assert r.status_code == 200
    assert r.json() == {"answer": "Sure", "suggest_research_item_id": first.id,
                        "suggest_research_item_name": "Laptop"}
    assert getattr(app.state.app, "jobs", None) is None  # no research job started


def test_unknown_suggestion_is_dropped(app, seeded):
    app.state.chat_agent = FakeAgent(ChatAnswer(answer="x", suggest_research_item_id="nope"))
    body = TestClient(app).post("/api/chat", json={"question": "q"}).json()
    assert body["suggest_research_item_id"] is None


def test_unknown_item_404(app):
    app.state.chat_agent = FakeAgent()
    r = TestClient(app).post("/api/chat", json={"question": "q", "item_id": "missing"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("body", [
    {}, {"question": ""}, {"question": "x" * 2001},
    {"question": "q", "history": [{"role": "system", "content": "x"}]},
    {"question": "q", "history": [{"role": "user", "content": "x"}] * 21},
])
def test_invalid_body(app, body):
    app.state.chat_agent = FakeAgent()
    r = TestClient(app).post("/api/chat", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_access_error_gives_502_with_help(app):
    app.state.chat_agent = FakeAgent(error=RuntimeError("AccessDenied: credentials expired"))
    r = TestClient(app).post("/api/chat", json={"question": "q"})
    assert r.status_code == 502
    error = r.json()["error"]
    assert error["code"] == "model_unavailable"
    assert texts.BEDROCK_ACCESS_ERROR in error["message"]


def test_factory_used_when_no_agent(app):
    app.state.app.chat_agent_factory = lambda: FakeAgent(ChatAnswer(answer="from factory"))
    r = TestClient(app).post("/api/chat", json={"question": "q"})
    assert r.json()["answer"] == "from factory"
    assert app.state.chat_agent is not None


def test_build_chat_agent_has_no_tools(monkeypatch):
    captured = {}
    monkeypatch.setattr(chat, "BedrockModel", lambda **kw: "model")
    monkeypatch.setattr(chat, "Agent", lambda **kw: captured.update(kw))
    settings = Settings(aws_region="eu-central-1", model_id="m", wishlist_path="x")
    chat.build_chat_agent(settings)
    assert captured["tools"] == []
    assert captured["system_prompt"] == chat.CHAT_SYSTEM_PROMPT
    assert captured["callback_handler"] is None
