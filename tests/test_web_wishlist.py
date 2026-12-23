"""Wishlist API tests: round trip, validation, item detail with report, errors."""

import pytest
from fastapi.testclient import TestClient

from shopping_agent import texts
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport, now_string
from shopping_agent.web.app import create_app

GOOD = {"name": "Sony TV", "link": "https://shop.example/tv", "budget": 8000}


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data_dir):
    settings = Settings(aws_region="eu-central-1", model_id="m",
                        wishlist_path=data_dir / "wishlist.json")
    return TestClient(create_app(settings, data_dir=data_dir))


def _option(name, price, confirmed=True, original=False, link="https://s.example/p"):
    return Option(name=name, is_original=original, price=price, store_name="Shop",
                  store_link=link, price_checked_at="2026-01-01 10:00" if price else None,
                  stock_status="in stock", delivery_info=None, pros=["a"], cons=["b"],
                  why_consider=None if original else "cheap", better_value=None if original else True,
                  price_confirmed=confirmed)


def _save_report(client, item_id, options, language="en", created_at=None):
    result = ResearchResult(options=options, shortfall_note="few", recommended_index=0,
                            recommendation="Buy it.")
    report = SavedReport(item_id=item_id, created_at=created_at or now_string(),
                         language=language, cut_short=True, result=result)
    client.app.state.app.reports.save(report)


def test_round_trip(client):
    r = client.post("/api/wishlist", json=GOOD)
    assert r.status_code == 201
    item = r.json()
    assert item["priority"] == "Medium" and item["timeline"] == "no rush"
    assert item["verdict"]["verdict"] == "not_researched" and item["price_display"] is None
    item_id = item["id"]

    assert [i["id"] for i in client.get("/api/wishlist").json()["items"]] == [item_id]
    detail = client.get(f"/api/wishlist/{item_id}").json()
    assert detail["report"] is None and detail["name"] == "Sony TV"

    r = client.put(f"/api/wishlist/{item_id}", json={"budget": "9 000", "priority": "high"})
    assert r.status_code == 200
    assert r.json()["budget"] == 9000 and r.json()["priority"] == "High"
    assert r.json()["name"] == "Sony TV"  # partial update keeps the rest

    assert client.delete(f"/api/wishlist/{item_id}").json() == {"ok": True}
    assert client.get("/api/wishlist").json() == {"items": []}


def test_sort_and_bad_sort(client):
    client.post("/api/wishlist", json={**GOOD, "name": "low", "priority": "Low"})
    client.post("/api/wishlist", json={**GOOD, "name": "high", "priority": "High"})
    names = [i["name"] for i in client.get("/api/wishlist?sort=priority").json()["items"]]
    assert names == ["high", "low"]
    names = [i["name"] for i in client.get("/api/wishlist?sort=created").json()["items"]]
    assert names == ["high", "low"]  # newest first
    assert client.get("/api/wishlist?sort=zzz").status_code == 400


def test_validation_names_all_fields_and_saves_nothing(client, data_dir):
    r = client.post("/api/wishlist", json={"name": " ", "link": "ftp://x", "budget": "abc",
                                           "priority": "urgent", "timeline": "soon"})
    assert r.status_code == 422
    error = r.json()["error"]
    assert set(error["fields"]) == {"name", "link", "budget", "priority", "timeline"}
    assert error["fields"]["name"] == texts.ERR_NAME
    assert not (data_dir / "wishlist.json").exists()


def test_validation_messages_in_norwegian_and_norwegian_words(client):
    client.put("/api/language", json={"language": "no"})
    r = client.post("/api/wishlist", json={**GOOD, "budget": 0})
    assert r.json()["error"]["fields"] == {"budget": texts.ERR_BUDGET}
    assert "ikke gyldig" in texts.ERR_BUDGET
    ok = client.post("/api/wishlist", json={**GOOD, "priority": "Høy", "timeline": "ingen hast"})
    assert ok.status_code == 201
    assert ok.json()["priority"] == "High" and ok.json()["timeline"] == "no rush"


def test_put_invalid_leaves_file_unchanged(client, data_dir):
    item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
    before = (data_dir / "wishlist.json").read_text(encoding="utf-8")
    r = client.put(f"/api/wishlist/{item_id}", json={"name": "New", "budget": "-5"})
    assert r.status_code == 422 and list(r.json()["error"]["fields"]) == ["budget"]
    assert (data_dir / "wishlist.json").read_text(encoding="utf-8") == before


def test_detail_with_report_and_options(client):
    item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
    _save_report(client, item_id, [
        _option("Orig", 7670, original=True),
        _option("Unconfirmed", 5000, confirmed=False, link="javascript:alert(1)"),
        _option("NoPrice", None),
    ], language="no")
    detail = client.get(f"/api/wishlist/{item_id}").json()
    report = detail["report"]
    assert report["language_differs"] is True and report["cut_short"] is True
    assert report["stale"] is False and report["age_days"] == 0
    orig, unconfirmed, noprice = report["options"]
    assert orig["price_display"] == "7 670 kr"
    assert orig["price_label"] == {"kind": "checked", "at": "2026-01-01 10:00"}
    assert orig["budget_fit"] == "yes" and orig["is_recommended"] is True
    assert unconfirmed["price_display"] is None
    assert unconfirmed["price_label"] == {"kind": "not_confirmed"}
    assert unconfirmed["budget_fit"] == "unknown" and unconfirmed["store_link"] is None
    assert noprice["price_display"] is None
    assert detail["price_strip"]["price_display"] == "7 670 kr"
    assert detail["verdict"]["verdict"] == "at_budget"
    listed = client.get("/api/wishlist").json()["items"][0]
    assert listed["price_display"] == "7 670 kr" and listed["report_created_at"]


def test_old_report_is_stale(client):
    item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
    _save_report(client, item_id, [_option("Orig", 7000, original=True)],
                 created_at="2020-01-01 10:00")
    report = client.get(f"/api/wishlist/{item_id}").json()["report"]
    assert report["stale"] is True and report["language_differs"] is False


def test_delete_removes_report(client):
    item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
    _save_report(client, item_id, [_option("Orig", 7000, original=True)])
    client.delete(f"/api/wishlist/{item_id}")
    assert client.app.state.app.reports.get(item_id) is None


def test_unknown_id_is_404(client):
    for call in (client.get, client.delete):
        r = call("/api/wishlist/nope")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.put("/api/wishlist/nope", json={"name": "x"}).status_code == 404


def test_corrupt_wishlist_file_unchanged(client, data_dir):
    data_dir.mkdir(parents=True)
    path = data_dir / "wishlist.json"
    path.write_text("{not json", encoding="utf-8")
    for r in (client.get("/api/wishlist"), client.post("/api/wishlist", json=GOOD)):
        assert r.status_code == 500 and r.json()["error"]["code"] == "data_file_error"
    assert path.read_text(encoding="utf-8") == "{not json"
