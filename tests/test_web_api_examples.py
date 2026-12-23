"""API example tests that fill the gaps left by the other test_web_*.py files.

Every test uses a temp data folder, a fake research function and a fake chat
agent. Nothing touches data/, Bedrock or the internet.
"""

import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from shopping_agent import main as terminal
from shopping_agent import preferences, research, texts, ui_texts
from shopping_agent.config import MissingSettingError, Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport, now_string
from shopping_agent.web import __main__ as web_main
from shopping_agent.web.app import create_app
from shopping_agent.web.chat import ChatAnswer
from shopping_agent.web.jobs import ResearchJobs
from shopping_agent.wishlist_store import WishlistStore

GOOD = {"name": "Sony TV", "link": "https://shop.example/tv", "budget": 8000}


def make_settings(data_dir):
    return Settings(aws_region="eu-central-1", model_id="m",
                    wishlist_path=data_dir / "wishlist.json")


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def app(data_dir):
    return create_app(make_settings(data_dir), data_dir=data_dir)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def state(app):
    return app.state.app


def _option(name, price, original=False, store="Shop"):
    return Option(
        name=name, is_original=original, price=price, store_name=store,
        store_link="https://shop.example/p", price_checked_at="2026-01-01 10:00",
        stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None if original else "cheap", better_value=None if original else True,
        price_confirmed=price is not None,
    )


def _save_report(state, item, options, language="en"):
    result = ResearchResult(options=options, shortfall_note=None, recommended_index=0,
                            recommendation="Buy it.")
    state.reports.save(SavedReport(item_id=item.id, created_at=now_string(),
                                   language=language, cut_short=False, result=result))


def _add(state, name="Printer", budget=1000.0):
    return state.wishlist.add(name=name, link="https://x.example/p", budget=budget)


# ---- 1.1 / 1.5: starting the dashboard --------------------------------------

def test_main_missing_setting_prints_name_and_exits(monkeypatch, capsys):
    def boom():
        raise MissingSettingError("SOME_SETTING")

    monkeypatch.setattr(web_main, "load_settings", boom)
    with pytest.raises(SystemExit) as stop:
        web_main.main()
    assert stop.value.code == 1
    assert "SOME_SETTING" in capsys.readouterr().out


def test_main_prints_local_address_and_binds_localhost(monkeypatch, capsys, data_dir):
    import uvicorn

    calls = {}
    monkeypatch.setattr(web_main, "load_settings", lambda: make_settings(data_dir))
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: calls.update(host=host, port=port))
    monkeypatch.setenv("DASHBOARD_PORT", "8123")
    web_main.main()
    assert "http://127.0.0.1:8123" in capsys.readouterr().out
    assert calls == {"host": "127.0.0.1", "port": 8123}


# ---- 1.2: foreign Origin / Host ----------------------------------------------

@pytest.mark.parametrize("headers", [{"Origin": "http://evil.example"}, {"Host": "evil.example"}])
def test_foreign_origin_or_host_blocked_on_many_routes(client, state, headers):
    item = _add(state)
    calls = [
        client.get("/api/home", headers=headers),
        client.get("/api/wishlist", headers=headers),
        client.get("/api/purchases", headers=headers),
        client.get("/api/research/status", headers=headers),
        client.post("/api/wishlist", json=GOOD, headers=headers),
        client.put(f"/api/wishlist/{item.id}", json={"name": "Hacked"}, headers=headers),
        client.delete(f"/api/wishlist/{item.id}", headers=headers),
        client.post(f"/api/wishlist/{item.id}/research", headers=headers),
        client.put("/api/language", json={"language": "no"}, headers=headers),
        client.post("/api/chat", json={"question": "hi"}, headers=headers),
    ]
    for r in calls:
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "forbidden"
    # Nothing was changed by the blocked calls.
    assert [i.name for i in state.wishlist.load()] == ["Printer"]
    assert texts.get_language() == "en"
    assert getattr(state, "jobs", None) is None


# ---- 1.3: same data folder as the terminal ------------------------------------

def test_create_app_without_data_dir_uses_settings_folder(tmp_path):
    folder = tmp_path / "terminal-data"
    settings = make_settings(folder)
    client = TestClient(create_app(settings))
    assert client.post("/api/wishlist", json=GOOD).status_code == 201
    assert WishlistStore(folder / "wishlist.json").load()[0].name == "Sony TV"
    client.put("/api/language", json={"language": "no"})
    assert preferences.load_language(preferences.preferences_path(settings.wishlist_path)) == "no"


# ---- 1.6: no secrets in answers -----------------------------------------------

def test_no_secret_in_any_main_answer(client, state, monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "SECRET-VALUE-123")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "SECRET-VALUE-123")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "SECRET-VALUE-123")
    monkeypatch.setenv("AWS_PROFILE", "SECRET-VALUE-123")
    client.app.state.chat_agent = lambda prompt, **kw: SimpleNamespace(
        structured_output=ChatAnswer(answer="ok"))
    item = _add(state)
    _save_report(state, item, [_option("Mine", 900, original=True)])
    paths = ["/api/texts?lang=en", "/api/texts?lang=no", "/api/language", "/api/home",
             "/api/watch", "/api/wishlist", f"/api/wishlist/{item.id}",
             f"/api/wishlist/{item.id}/purchase-defaults", "/api/purchases",
             "/api/research/status", "/api/wishlist/nope", "/api/texts?lang=zz", "/"]
    answers = [client.get(p) for p in paths]
    answers.append(client.post("/api/chat", json={"question": "hi"}))
    answers.append(client.post("/api/wishlist", json={}))
    for r in answers:
        assert "SECRET-VALUE-123" not in r.text


# ---- 2.1 / 2.8: home -----------------------------------------------------------

def test_home_has_three_sections_in_order_without_research(client, state, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("research must not run")

    monkeypatch.setattr(research, "research_item", boom)
    monkeypatch.setattr(research, "build_agent", boom)
    item = _add(state, budget=1000)
    _save_report(state, item, [_option("Alt", 800)])
    data = client.get("/api/home").json()
    sections = [k for k in data if k in ("worth_a_look", "planning", "purchased")]
    assert sections == ["worth_a_look", "planning", "purchased"]
    assert getattr(client.app.state, "jobs", None) is None


# ---- 3.3 / 3.4: one wishlist file shared with the terminal -----------------------

def test_api_add_is_seen_by_wishlist_store(client, data_dir):
    client.post("/api/wishlist", json=GOOD)
    items = WishlistStore(data_dir / "wishlist.json").load()
    assert [(i.name, i.budget) for i in items] == [("Sony TV", 8000)]


def test_terminal_add_is_seen_by_api(client, data_dir):
    WishlistStore(data_dir / "wishlist.json").add(
        name="Lamp", link="https://l.example", budget=300)
    assert [i["name"] for i in client.get("/api/wishlist").json()["items"]] == ["Lamp"]


# ---- 4.5: delete keeps the others --------------------------------------------------

def test_delete_removes_only_that_item(client, state):
    keep, drop = _add(state, "Keep"), _add(state, "Drop")
    assert client.delete(f"/api/wishlist/{drop.id}").status_code == 200
    assert [i["id"] for i in client.get("/api/wishlist").json()["items"]] == [keep.id]


# ---- 5.3: other screens work while research runs ------------------------------------

def test_other_routes_work_while_job_runs(client, app, state):
    item = _add(state)
    release = threading.Event()

    def slow(it, agent):
        release.wait(5)
        return ResearchResult(options=[_option("Mine", 900, original=True)],
                              shortfall_note=None, recommended_index=0,
                              recommendation="x"), []

    jobs = ResearchJobs(state.settings, state.reports, agent_factory=lambda: object(),
                        research_fn=slow)
    app.state.jobs = jobs
    assert client.post(f"/api/wishlist/{item.id}/research").status_code == 202
    try:
        assert client.get("/api/research/status").json()["state"] == "running"
        for path in ("/api/home", "/api/wishlist", "/api/watch", "/api/purchases",
                     f"/api/wishlist/{item.id}"):
            assert client.get(path).status_code == 200
    finally:
        release.set()
        jobs.wait(5)
    assert client.get("/api/research/status").json()["state"] == "done"


# ---- 6.6 / 7.8: your product, verdict word and icon -----------------------------------

def test_your_product_flag_on_original_option_only(client, state):
    item = _add(state)
    _save_report(state, item, [_option("Mine", 900, original=True), _option("Alt", 800)])
    options = client.get(f"/api/wishlist/{item.id}").json()["report"]["options"]
    assert [o["is_original"] for o in options] == [True, False]
    for lang in ("en", "no"):
        assert ui_texts.get_ui_texts(lang)["verdict_not_researched"]  # labels exist
    assert texts.EN["REPORT_YOUR_PRODUCT"] and texts.NO["REPORT_YOUR_PRODUCT"]


@pytest.mark.parametrize("price, expected", [
    (None, "not_researched"), (800, "good_moment"), (950, "at_budget"),
    (1050, "close"), (1200, "wait"),
])
def test_verdict_has_word_key_and_icon(client, state, price, expected):
    item = _add(state, budget=1000)
    if price is not None:
        _save_report(state, item, [_option("Mine", price, original=True)])
    verdict = client.get(f"/api/wishlist/{item.id}").json()["verdict"]
    assert verdict["verdict"] == expected and verdict["icon"]
    for lang in ("en", "no"):
        words = client.get(f"/api/texts?lang={lang}").json()
        assert words[f"verdict_{expected}"].strip()  # the word
        assert words[f"verdict_icon_{expected}"] == verdict["icon"]  # same icon


# ---- 9.2: purchase pre-fill and validation text --------------------------------------

def test_purchase_prefill_from_best_confirmed_price(client, state):
    item = _add(state)
    _save_report(state, item, [_option("Mine", 900, original=True, store="A"),
                               _option("Alt", 700, store="B")])
    d = client.get(f"/api/wishlist/{item.id}/purchase-defaults").json()
    assert d["store_name"] == "B" and d["price"] == 700.0 and d["purchased_on"]


# ---- 9.7: delete a purchase sets the item active again ---------------------------------

def test_delete_purchase_sets_item_active(client, state):
    item = _add(state)
    rec = client.post(f"/api/wishlist/{item.id}/purchase",
                      json={"store_name": "A", "price": 10, "purchased_on": "2025-01-01"}).json()
    assert state.wishlist.get_by_id(item.id).status == "purchased"
    client.delete(f"/api/purchases/{rec['id']}")
    assert state.wishlist.get_by_id(item.id).status == "active"
    assert client.get(f"/api/wishlist/{item.id}").json()["status"] == "active"


# ---- 9.8: no route that buys anything ----------------------------------------------------

def test_no_buying_routes(app):
    words = ("buy", "order", "checkout", "pay", "send")
    for route in app.routes:
        path = getattr(route, "path", "")
        for word in words:
            assert word not in path.lower(), path
        assert getattr(route, "methods", None) is None or route.methods <= {
            "GET", "HEAD", "POST", "PUT", "DELETE"}


# ---- 11.4: watch -----------------------------------------------------------------------------

def test_watch_message_in_both_languages_and_lists_all_items(client, state):
    a, b = _add(state, "A"), _add(state, "B")
    client.post(f"/api/wishlist/{b.id}/purchase",
                json={"store_name": "S", "price": 5, "purchased_on": "2025-01-01"})
    data = client.get("/api/watch").json()
    assert sorted(r["name"] for r in data["items"]) == ["A", "B"]
    for lang in ("en", "no"):
        assert ui_texts.get_ui_texts(lang)[data["message_key"]].strip()


# ---- 12.4 / 12.5 / 12.6 / 12.7 ----------------------------------------------------------------

def test_language_survives_new_app(client, data_dir):
    client.put("/api/language", json={"language": "no"})
    assert (data_dir / "preferences.json").exists()
    texts.set_language("en")
    again = TestClient(create_app(make_settings(data_dir), data_dir=data_dir))
    assert again.get("/api/language").json()["language"] == "no"


def test_research_report_and_chat_use_current_language(client, app, state):
    item = _add(state)
    seen = {}

    def fake(it, agent):
        seen["language"] = texts.get_language()
        return ResearchResult(options=[_option("Mine", 900, original=True)],
                              shortfall_note=None, recommended_index=0,
                              recommendation="x"), []

    jobs = ResearchJobs(state.settings, state.reports, agent_factory=lambda: object(),
                        research_fn=fake)
    app.state.jobs = jobs
    client.put("/api/language", json={"language": "no"})
    client.post(f"/api/wishlist/{item.id}/research")
    jobs.wait(5)
    assert seen["language"] == "no" and state.reports.get(item.id).language == "no"

    prompts = []

    def agent(prompt, **kw):
        prompts.append(prompt)
        return SimpleNamespace(structured_output=ChatAnswer(answer="ja"))

    app.state.chat_agent = agent
    client.post("/api/chat", json={"question": "hei"})
    assert "Skriv all tekst på norsk" in prompts[0]


@pytest.mark.parametrize("lang", ["en", "no"])
def test_price_format_same_in_both_languages(client, state, lang):
    client.put("/api/language", json={"language": lang})
    item = _add(state, budget=8000)
    _save_report(state, item, [_option("Mine", 7670, original=True)], language=lang)
    detail = client.get(f"/api/wishlist/{item.id}").json()
    assert detail["price_strip"]["price_display"] == "7 670 kr"
    assert detail["report"]["options"][0]["price_display"] == "7 670 kr"
    assert client.get("/api/home").json()["planning"][0]["best_price_display"] == "7 670 kr"


def test_language_differs_flag(client, state):
    item = _add(state)
    _save_report(state, item, [_option("Mine", 900, original=True)], language="en")
    assert client.get(f"/api/wishlist/{item.id}").json()["report"]["language_differs"] is False
    client.put("/api/language", json={"language": "no"})
    assert client.get(f"/api/wishlist/{item.id}").json()["report"]["language_differs"] is True


# ---- error shape and Norwegian validation messages -----------------------------------------------

def test_every_error_answer_has_code_and_message(client, state):
    item = _add(state)
    answers = [
        client.get("/api/wishlist/nope"),
        client.put("/api/wishlist/nope", json={"name": "x"}),
        client.delete("/api/wishlist/nope"),
        client.post("/api/wishlist/nope/research"),
        client.get("/api/wishlist/nope/purchase-defaults"),
        client.post("/api/wishlist/nope/purchase", json={}),
        client.put("/api/purchases/nope", json={"price": 1}),
        client.delete("/api/purchases/nope"),
        client.post("/api/chat", json={"question": "q", "item_id": "nope"}),
        client.post("/api/wishlist", json={"name": ""}),
        client.put(f"/api/wishlist/{item.id}", json={"budget": "abc"}),
        client.post(f"/api/wishlist/{item.id}/purchase", json={"price": 0}),
        client.post("/api/chat", json={}),
        client.put("/api/language", json={}),
        client.put("/api/language", json={"language": "fr"}),
        client.get("/api/texts?lang=xx"),
        client.get("/api/wishlist?sort=zzz"),
    ]
    statuses = {r.status_code for r in answers}
    assert {400, 404, 422} <= statuses
    for r in answers:
        assert r.status_code in (400, 404, 422)
        error = r.json()["error"]
        assert isinstance(error["code"], str) and error["code"]
        assert isinstance(error["message"], str) and error["message"]


def test_validation_and_not_found_messages_switch_to_norwegian(client):
    english = client.post("/api/wishlist", json={"name": ""}).json()["error"]
    missing_en = client.get("/api/wishlist/nope").json()["error"]["message"]
    client.put("/api/language", json={"language": "no"})
    norwegian = client.post("/api/wishlist", json={"name": ""}).json()["error"]
    assert norwegian["fields"]["name"] == texts.NO["ERR_NAME"]
    assert norwegian["fields"]["name"] != english["fields"]["name"]
    assert norwegian["message"] == texts.NO["INVALID_REQUEST"]
    assert client.get("/api/wishlist/nope").json()["error"]["message"] != missing_en


# ---- 15.8: the terminal chat still works --------------------------------------------------------------

def test_terminal_session_add_list_quit(tmp_path):
    store = WishlistStore(tmp_path / "terminal" / "wishlist.json")
    answers = iter(["add", "Desk", "https://desk.example", "2000", "", "", "", "list", "quit"])
    out = []
    terminal.run_chat(store, input_fn=lambda prompt="": next(answers), output_fn=out.append)
    assert [i.name for i in store.load()] == ["Desk"]
    assert any("Desk" in line for line in out[2:])
    assert out[-1] == texts.GOODBYE
