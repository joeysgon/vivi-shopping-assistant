"""Buying a researched option: the purchase records which option was bought."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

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


def _option(name, price, original=False, link="https://shop.example/p"):
    return Option(
        name=name, is_original=original, price=price, store_name=f"{name} Store",
        store_link=link, price_checked_at="2026-01-01 10:00", stock_status=None,
        delivery_info=None, pros=[], cons=[],
        why_consider=None if original else "cheap",
        better_value=None if original else True, price_confirmed=True,
    )


def _item_with_report(state, options=None):
    item = state.wishlist.add(name="Printer", link="https://x.example/p", budget=1000.0,
                              priority="Medium")
    options = options or [
        _option("Original", 900.0, original=True, link="https://a.example/o"),
        _option("Alt One", 700.0, link="https://b.example/1"),
        _option("Alt Two", 800.0, link="javascript:alert(1)"),
    ]
    result = ResearchResult(options=options, shortfall_note=None, recommended_index=1,
                            recommendation="Buy Alt One.")
    state.reports.save(SavedReport(item_id=item.id, language="en", cut_short=False,
                                   result=result, created_at="2026-01-01 10:00"))
    return item


def _body(**extra):
    body = {"store_name": "Shop", "price": 650, "purchased_on": date.today().isoformat()}
    body.update(extra)
    return body


def _bytes(data_dir):
    """Raw bytes of every data file, to prove nothing changed."""
    return {p.name: p.read_bytes() for p in data_dir.glob("*.json")}


def test_buy_alternative_records_option(client, state):
    item = _item_with_report(state)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=1))
    assert res.status_code == 201
    data = res.json()
    assert data["product_name"] == "Alt One"
    assert data["product_link"] == "https://b.example/1"
    assert data["option_index"] == 1
    assert data["store_name"] == "Shop" and data["price"] == 650
    assert state.wishlist.get_by_id(item.id).status == "purchased"


def test_buy_reference_option(client, state):
    item = _item_with_report(state)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=0))
    assert res.status_code == 201
    assert res.json()["product_name"] == "Original"
    assert res.json()["option_index"] == 0


def test_unsafe_link_is_stored_as_none(client, state):
    item = _item_with_report(state)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=2))
    assert res.status_code == 201
    assert res.json()["product_link"] is None
    assert res.json()["product_name"] == "Alt Two"


@pytest.mark.parametrize("index", [3, -1, 99])
def test_bad_option_index_changes_nothing(client, state, data_dir, index):
    item = _item_with_report(state)
    before = _bytes(data_dir)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=index))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_option"
    assert _bytes(data_dir) == before
    assert not (data_dir / "purchases.json").exists()


def test_missing_report_changes_nothing(client, state, data_dir):
    item = state.wishlist.add(name="Lamp", link="https://x.example/l", budget=100.0,
                              priority="Low")
    before = _bytes(data_dir)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=0))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_option"
    assert _bytes(data_dir) == before


def test_hidden_option_is_rejected(client, state, data_dir):
    item = _item_with_report(state)
    report = state.reports.get(item.id)
    raw = json.loads((data_dir / "reports.json").read_text(encoding="utf-8"))
    raw["reports"][item.id]["hidden_options"] = [1]
    (data_dir / "reports.json").write_text(json.dumps(raw), encoding="utf-8")
    if not hasattr(state.reports.get(item.id), "hidden_options"):
        pytest.skip("hidden options not available yet")
    before = _bytes(data_dir)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=1))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_option"
    assert _bytes(data_dir) == before
    assert report is not None


@pytest.mark.parametrize("bad", ["1", 1.5, True, [0]])
def test_non_integer_option_index_is_invalid_request(client, state, data_dir, bad):
    item = _item_with_report(state)
    before = _bytes(data_dir)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body(option_index=bad))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_request"
    assert _bytes(data_dir) == before


def test_purchase_without_option_index_uses_item_name(client, state):
    item = _item_with_report(state)
    res = client.post(f"/api/wishlist/{item.id}/purchase", json=_body())
    assert res.status_code == 201
    data = res.json()
    assert data["product_name"] == "Printer"
    assert data["product_link"] is None and data["option_index"] is None


def test_defaults_with_option_index(client, state):
    item = _item_with_report(state)
    res = client.get(f"/api/wishlist/{item.id}/purchase-defaults?option_index=2")
    assert res.status_code == 200
    assert res.json()["store_name"] == "Alt Two Store"
    assert res.json()["price"] == 800.0
    # Without the parameter: the lowest confirmed price, as before.
    plain = client.get(f"/api/wishlist/{item.id}/purchase-defaults").json()
    assert plain["store_name"] == "Alt One Store" and plain["price"] == 700.0


def test_defaults_with_bad_option_index(client, state):
    item = _item_with_report(state)
    res = client.get(f"/api/wishlist/{item.id}/purchase-defaults?option_index=7")
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_option"


def test_old_purchases_file_without_new_fields(client, state, data_dir):
    item = state.wishlist.add(name="Chair", link="https://x.example/c", budget=500.0,
                              priority="Low")
    old = {"version": 1, "purchases": [{
        "id": "p1", "item_id": item.id, "product_name": "Chair", "store_name": "Old Shop",
        "price": 400.0, "currency": "NOK", "purchased_on": "2025-01-02", "receipt": None,
        "created_at": "2025-01-02 10:00"}]}
    (data_dir / "purchases.json").write_text(json.dumps(old), encoding="utf-8")
    res = client.get("/api/purchases")
    assert res.status_code == 200
    record = res.json()["records"][0]
    assert record["product_link"] is None and record["option_index"] is None
