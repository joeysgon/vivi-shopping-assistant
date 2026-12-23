"""API tests for home, watch and purchases (temp data folder, no research engine)."""

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from shopping_agent import research, texts
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.web.app import create_app


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def app(data_dir):
    settings = Settings(aws_region="eu-central-1", model_id="m",
                        wishlist_path=data_dir / "wishlist.json")
    return create_app(settings, data_dir=data_dir)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def state(app):
    return app.state.app


def _option(name, price, store="Shop", original=False, confirmed=True):
    return Option(
        name=name, is_original=original, price=price, store_name=store,
        store_link="https://shop.example/p", price_checked_at="2026-01-01 10:00",
        stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None if original else "cheap", better_value=None if original else True,
        price_confirmed=confirmed,
    )


def _add_item(state, name="Printer", budget=1000.0, priority="Medium"):
    return state.wishlist.add(name=name, link="https://x.example/p", budget=budget,
                              priority=priority)


def _report(state, item, options, created_at=None):
    result = ResearchResult(options=options, shortfall_note="few", recommended_index=0,
                            recommendation="Buy it.")
    state.reports.save(SavedReport(
        item_id=item.id, language="en", cut_short=False, result=result,
        created_at=created_at or datetime.now().strftime("%Y-%m-%d %H:%M")))


def test_home_empty_wishlist(client):
    data = client.get("/api/home").json()
    assert data["has_items"] is False
    assert data["worth_a_look"] == [] and data["planning"] == []
    assert data["language"] == "en"
    assert data["purchased"]["recent"] == []


def test_home_does_not_run_research(client, state, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("research must not start")

    monkeypatch.setattr(research, "research_item", boom)
    monkeypatch.setattr(research, "build_agent", boom)
    _add_item(state)
    assert client.get("/api/home").status_code == 200
    assert client.get("/api/watch").status_code == 200


def test_home_worth_a_look_with_display(client, state):
    item = _add_item(state, budget=1000)
    _report(state, item, [_option("Mine", 1200, original=True),
                          _option("Alt", 800, store="Elkjop")])
    data = client.get("/api/home").json()
    assert data["has_items"] is True
    [entry] = data["worth_a_look"]
    assert entry["item_id"] == item.id and entry["store_name"] == "Elkjop"
    assert entry["price_display"] == "800 kr"
    assert data["planning"][0]["best_price_display"] == "800 kr"


def test_home_planning_limit_three(client, state):
    for i in range(5):
        _add_item(state, name=f"Item {i}")
    data = client.get("/api/home").json()
    assert len(data["planning"]) == 3
    assert data["worth_a_look"] == []


def test_purchase_flow(client, state):
    item = _add_item(state, budget=1000)
    _report(state, item, [_option("Mine", 1200, store="Pricey", original=True),
                          _option("Alt", 800, store="Elkjop"),
                          _option("Unconfirmed", 100, store="Fake", confirmed=False)])
    defaults = client.get(f"/api/wishlist/{item.id}/purchase-defaults").json()
    assert defaults == {"store_name": "Elkjop", "price": 800.0,
                        "purchased_on": date.today().isoformat()}

    # Field errors, one per field, nothing saved.
    for body, field in [
        ({"store_name": " ", "price": 5, "purchased_on": "2020-01-01"}, "store_name"),
        ({"store_name": "A", "price": 0, "purchased_on": "2020-01-01"}, "price"),
        ({"store_name": "A", "price": 5, "purchased_on": "2999-01-01"}, "purchased_on"),
    ]:
        r = client.post(f"/api/wishlist/{item.id}/purchase", json=body)
        assert r.status_code == 422
        err = r.json()["error"]
        assert list(err["fields"]) == [field]
        assert err["fields"][field] == getattr(texts, "ERR_PURCHASE_" + {
            "store_name": "STORE", "price": "PRICE", "purchased_on": "DATE"}[field])
    assert state.purchases.all() == []

    r = client.post(f"/api/wishlist/{item.id}/purchase",
                    json={"store_name": "Elkjop", "price": "799,50", "purchased_on": "2026-01-02"})
    assert r.status_code == 201
    record = r.json()
    assert record["price"] == 799.5 and record["product_name"] == "Printer"
    assert record["price_display"] == "799.50 kr"
    assert state.wishlist.get_by_id(item.id).status == "purchased"
    assert client.get("/api/home").json()["worth_a_look"] == []

    again = client.post(f"/api/wishlist/{item.id}/purchase",
                        json={"store_name": "A", "price": 5, "purchased_on": "2026-01-02"})
    assert again.status_code == 409
    assert len(state.purchases.all()) == 1


def test_purchase_validation_message_norwegian(client, state):
    item = _add_item(state)
    client.put("/api/language", json={"language": "no"})
    r = client.post(f"/api/wishlist/{item.id}/purchase",
                    json={"store_name": "", "price": 5, "purchased_on": "2020-01-01"})
    assert r.json()["error"]["fields"]["store_name"] == texts.NO["ERR_PURCHASE_STORE"]


def test_defaults_empty_and_unknown_item(client, state):
    item = _add_item(state)
    d = client.get(f"/api/wishlist/{item.id}/purchase-defaults").json()
    assert d["store_name"] == "" and d["price"] is None
    assert client.get("/api/wishlist/nope/purchase-defaults").status_code == 404
    assert client.post("/api/wishlist/nope/purchase", json={}).status_code == 404


def test_purchases_list_search_filter_totals(client, state):
    a, b, c = _add_item(state, "Red lamp"), _add_item(state, "Blue lamp"), _add_item(state, "Desk")
    for item, store, price, day in [(a, "Elkjop", 100, "2025-03-01"),
                                    (b, "Power", 50, "2025-04-01"),
                                    (c, "Elkjop", 200, "2026-01-05")]:
        r = client.post(f"/api/wishlist/{item.id}/purchase",
                        json={"store_name": store, "price": price, "purchased_on": day})
        assert r.status_code == 201
    data = client.get("/api/purchases").json()
    assert [r["product_name"] for r in data["records"]] == ["Desk", "Blue lamp", "Red lamp"]
    assert data["totals_by_year"] == {"2026": 200.0, "2025": 150.0}
    assert data["totals_display"]["2025"] == "150 kr"
    assert data["stores"] == ["Elkjop", "Power"]
    lamps = client.get("/api/purchases", params={"q": "LAMP"}).json()
    assert len(lamps["records"]) == 2
    both = client.get("/api/purchases", params={"q": "lamp", "store": "elkjop"}).json()
    assert [r["product_name"] for r in both["records"]] == ["Red lamp"]
    assert both["totals_by_year"] == {"2025": 100.0}


def test_edit_and_delete_purchase(client, state):
    item = _add_item(state)
    rec = client.post(f"/api/wishlist/{item.id}/purchase",
                      json={"store_name": "A", "price": 10, "purchased_on": "2025-01-01"}).json()
    r = client.put(f"/api/purchases/{rec['id']}", json={"price": 12})
    assert r.status_code == 200
    assert r.json()["price"] == 12.0 and r.json()["store_name"] == "A"
    bad = client.put(f"/api/purchases/{rec['id']}", json={"price": -1})
    assert bad.status_code == 422 and list(bad.json()["error"]["fields"]) == ["price"]
    assert state.purchases.get(rec["id"]).price == 12.0

    assert client.delete(f"/api/purchases/{rec['id']}").status_code == 200
    assert state.purchases.all() == []
    assert state.wishlist.get_by_id(item.id).status == "active"
    assert client.delete(f"/api/purchases/{rec['id']}").status_code == 404
    assert client.put("/api/purchases/nope", json={"price": 1}).status_code == 404


def test_delete_purchase_when_item_already_removed(client, state):
    item = _add_item(state)
    rec = client.post(f"/api/wishlist/{item.id}/purchase",
                      json={"store_name": "A", "price": 10, "purchased_on": "2025-01-01"}).json()
    state.wishlist.remove(item.id)
    assert client.delete(f"/api/purchases/{rec['id']}").status_code == 200
    assert state.purchases.all() == []


def test_watch_list(client, state):
    fresh = _add_item(state, "Fresh")
    old = _add_item(state, "Old")
    _add_item(state, "None")
    _report(state, fresh, [_option("Mine", 900, original=True)], "2026-01-01 10:00")
    old_time = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M")
    _report(state, old, [_option("Mine", 900, original=True)], old_time)
    data = client.get("/api/watch").json()
    assert data["message_key"] == "watch_message"
    rows = {r["name"]: r for r in data["items"]}
    assert rows["Fresh"]["last_report_at"] == "2026-01-01 10:00"
    assert rows["Old"]["stale"] is True
    assert rows["None"]["last_report_at"] is None and rows["None"]["stale"] is False
    assert rows["None"]["status"] == "active"
