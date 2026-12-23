"""Property test: hiding and showing options never change the saved data."""

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.web.app import create_app

GOOD = {"name": "Sony TV", "link": "https://shop.example/tv", "budget": 8000}


def _option(i, original):
    return Option(name=f"opt{i}", is_original=original, price=1000 + i, store_name="Shop",
                  store_link=f"https://s.example/{i}", price_checked_at="2026-01-01 10:00",
                  stock_status="in stock", delivery_info=None, pros=["a"], cons=["b"],
                  why_consider=None if original else "cheap",
                  better_value=None if original else True, price_confirmed=True)


def _files(data_dir):
    return {p.name: p.read_bytes() for p in sorted(Path(data_dir).glob("*.json"))}


@st.composite
def scenarios(draw):
    n = draw(st.integers(min_value=1, max_value=6))
    original = draw(st.integers(min_value=0, max_value=n - 1))
    calls = draw(st.lists(st.integers(min_value=-2, max_value=n + 1), max_size=12))
    return n, original, calls


# Feature: vivi-ui-update, Property 2: Hiding and showing do not change the data
# **Validates: Requirements 6.1, 6.6, 6.8, 6.10**
@settings(max_examples=100, deadline=None)
@given(scenarios())
def test_hiding_and_showing_do_not_change_the_data(scenario):
    n, original, calls = scenario
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        cfg = Settings(aws_region="eu-central-1", model_id="m",
                       wishlist_path=data_dir / "wishlist.json")
        client = TestClient(create_app(cfg, data_dir=data_dir))
        item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
        result = ResearchResult(
            options=[_option(i, i == original) for i in range(n)],
            shortfall_note=None, recommended_index=original, recommendation="Buy it.")
        reports = client.app.state.app.reports
        reports.save(SavedReport(item_id=item_id, created_at="2026-01-01 10:00",
                                 language="en", cut_short=False, result=result))
        start = reports.get(item_id)

        def check_unchanged_data():
            saved = reports.get(item_id)
            assert saved.result == start.result
            assert saved.created_at == start.created_at
            assert saved.language == start.language
            assert saved.cut_short == start.cut_short

        expected = set()
        for index in calls:
            before = _files(data_dir)
            r = client.post(f"/api/wishlist/{item_id}/options/{index}/hide")
            if 0 <= index < n and index != original:
                assert r.status_code == 200
                expected.add(index)
                assert r.json() == {"hidden_options": sorted(expected)}
            else:
                assert r.status_code == 400
                assert r.json()["error"]["code"] == "invalid_option"
                assert _files(data_dir) == before
            assert reports.get(item_id).hidden_options == sorted(expected)
            check_unchanged_data()

        report = client.get(f"/api/wishlist/{item_id}").json()["report"]
        assert [o["index"] for o in report["options"]] == [i for i in range(n) if i not in expected]
        assert [o["name"] for o in report["options"]] == [f"opt{i}" for i in range(n) if i not in expected]

        r = client.post(f"/api/wishlist/{item_id}/options/show-all")
        assert r.status_code == 200 and r.json() == {"hidden_options": []}
        assert reports.get(item_id).hidden_options == []
        check_unchanged_data()
        after_first = _files(data_dir)
        assert client.post(f"/api/wishlist/{item_id}/options/show-all").status_code == 200
        assert _files(data_dir) == after_first
        check_unchanged_data()
