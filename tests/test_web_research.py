"""Research job and routes: fake research function, no Bedrock, no network."""

import threading

import pytest
from fastapi.testclient import TestClient

from shopping_agent import texts, tools
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.research import ResearchError
from shopping_agent.web.app import create_app
from shopping_agent.web.jobs import ResearchJobs


def make_result(name="Thing") -> ResearchResult:
    option = Option(
        name=name, is_original=True, price=100.0, store_name="Shop",
        store_link="https://shop.example/x", price_checked_at="2026-01-01 10:00",
        stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None, better_value=None, price_confirmed=True,
    )
    return ResearchResult(options=[option], shortfall_note=None,
                          recommended_index=0, recommendation="Buy it.")


@pytest.fixture
def env(tmp_path):
    data_dir = tmp_path / "data"
    settings = Settings(
        aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json",
        research_time_limit_seconds=123, research_max_page_reads=7, research_max_searches=9,
    )
    app = create_app(settings, data_dir=data_dir)
    state = app.state.app
    item = state.wishlist.add(name="Thing", link="https://shop.example/x", budget=500.0)
    return TestClient(app), app, state, item


def install(app, state, research_fn, **kwargs):
    jobs = ResearchJobs(state.settings, state.reports, agent_factory=lambda: object(),
                        research_fn=research_fn, **kwargs)
    app.state.jobs = jobs
    return jobs


def test_progress_lines_in_order_and_report_saved(env):
    client, app, state, item = env
    texts.set_language("no")

    def fake(it, agent):
        tools.research_budget.progress("search", "first")
        tools.research_budget.progress("read", "shop.example")
        tools.research_budget.cut_short = True
        return make_result(), ["small problem"]

    jobs = install(app, state, fake)
    r = client.post(f"/api/wishlist/{item.id}/research")
    assert r.status_code == 202 and r.json()["state"] in ("running", "done")
    jobs.wait(5)
    body = client.get("/api/research/status").json()
    assert body["state"] == "done"
    assert body["item_id"] == item.id and body["item_name"] == "Thing"
    assert body["progress_lines"] == [texts.progress_line("search", "first"),
                                      texts.progress_line("read", "shop.example")]
    assert body["cut_short"] is True and body["problems"] == ["small problem"]
    assert body["finished_at"] and body["error"] is None
    saved = state.reports.get(item.id)
    assert isinstance(saved, SavedReport)
    assert saved.language == "no" and saved.cut_short is True
    assert saved.result == make_result()


def test_uses_terminal_limits(env):
    client, app, state, item = env
    seen = {}

    def fake(it, agent):
        b = tools.research_budget
        seen.update(t=b.max_seconds, p=b.max_page_reads, s=b.max_searches)
        return make_result(), []

    jobs = install(app, state, fake)
    client.post(f"/api/wishlist/{item.id}/research")
    jobs.wait(5)
    assert seen == {"t": 123, "p": 7, "s": 9}
    assert state.reports.get(item.id).cut_short is False


def test_second_start_while_running_is_409(env):
    client, app, state, item = env
    release = threading.Event()

    def fake(it, agent):
        release.wait(5)
        return make_result(), []

    jobs = install(app, state, fake)
    assert client.post(f"/api/wishlist/{item.id}/research").status_code == 202
    r = client.post(f"/api/wishlist/{item.id}/research")
    assert r.status_code == 409
    error = r.json()["error"]
    assert error["code"] == "research_busy" and "Thing" in error["message"]
    assert client.get("/api/research/status").json()["state"] == "running"
    release.set()
    jobs.wait(5)
    assert client.get("/api/research/status").json()["state"] == "done"
    assert client.post(f"/api/wishlist/{item.id}/research").status_code == 202
    jobs.wait(5)


def test_unknown_item_is_404(env):
    client, app, state, _ = env
    install(app, state, lambda it, a: (make_result(), []))
    r = client.post("/api/wishlist/nope/research")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_idle_status_by_default_and_lazy_jobs(env):
    client, app, state, _ = env
    assert client.get("/api/research/status").json()["state"] == "idle"
    assert isinstance(app.state.jobs, ResearchJobs)


@pytest.mark.parametrize("boom, expected", [
    (ResearchError("Login problem, check AWS."), "Login problem, check AWS."),
    (RuntimeError("kaput"), None),
])
def test_failure_keeps_old_report(env, boom, expected):
    client, app, state, item = env
    old = SavedReport(item_id=item.id, created_at="2026-01-01 10:00", language="en",
                      cut_short=False, result=make_result("Old"))
    state.reports.save(old)

    def fake(it, agent):
        raise boom

    jobs = install(app, state, fake)
    client.post(f"/api/wishlist/{item.id}/research")
    jobs.wait(5)
    body = client.get("/api/research/status").json()
    assert body["state"] == "failed"
    assert body["error"] == (expected or texts.research_error("kaput"))
    assert state.reports.get(item.id) == old


def test_hanging_job_frees_slot_and_late_result_ignored(env):
    client, app, state, item = env
    now = {"t": 0.0}
    release = threading.Event()

    def hang(it, agent):
        release.wait(5)
        return make_result(), []

    jobs = install(app, state, hang, margin_seconds=60, clock=lambda: now["t"])
    client.post(f"/api/wishlist/{item.id}/research")
    now["t"] = 123 + 60  # not past the limit yet
    assert client.get("/api/research/status").json()["state"] == "running"
    now["t"] = 123 + 61
    body = client.get("/api/research/status").json()
    assert body["state"] == "failed" and body["error"] == texts.RESEARCH_TIMEOUT

    # The slot is free: a new job can start (this one finishes at once).
    jobs.research_fn = lambda it, a: (make_result("Second"), [])
    assert client.post(f"/api/wishlist/{item.id}/research").status_code == 202
    release.set()  # the old thread ends now; its result must not count
    jobs.wait(5)
    assert client.get("/api/research/status").json()["state"] == "done"
    assert state.reports.get(item.id).result.options[0].name == "Second"


def test_busy_text_in_both_languages():
    assert "{name}" in texts.EN["RESEARCH_BUSY"] and "{name}" in texts.NO["RESEARCH_BUSY"]
