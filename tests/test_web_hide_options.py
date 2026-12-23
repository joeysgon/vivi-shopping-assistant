"""Hide / show options and the extra purchase fields in the wishlist answers."""

import pytest
from fastapi.testclient import TestClient

from shopping_agent import texts
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport, now_string
from shopping_agent.web.app import create_app

GOOD = {"name": "Sony TV", "link": "https://shop.example/tv", "budget": 8000}
PURCHASE = {"store_name": "Shop", "price": 6500, "purchased_on": "2026-01-02"}


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data_dir):
    settings = Settings(aws_region="eu-central-1", model_id="m",
                        wishlist_path=data_dir / "wishlist.json")
    return TestClient(create_app(settings, data_dir=data_dir))


def _option(name, price, original=False):
    return Option(name=name, is_original=original, price=price, store_name="Shop",
                  store_link=f"https://s.example/{name}", price_checked_at="2026-01-01 10:00",
                  stock_status="in stock", delivery_info=None, pros=["a"], cons=["b"],
                  why_consider=None if original else "cheap",
                  better_value=None if original else True, price_confirmed=True)


def _setup(client, with_report=True):
    """An item with a report: 0 = original (9000), 1 = 7000, 2 = 6000. Recommended: 1."""
    item_id = client.post("/api/wishlist", json=GOOD).json()["id"]
    if with_report:
        result = ResearchResult(
            options=[_option("orig", 9000, True), _option("alt1", 7000), _option("alt2", 6000)],
            shortfall_note=None, recommended_index=1, recommendation="Buy alt1.")
        client.app.state.app.reports.save(SavedReport(
            item_id=item_id, created_at=now_string(), language="en",
            cut_short=False, result=result))
    return item_id


def _files(data_dir):
    """All data files as bytes, to prove that nothing changed."""
    return {p.name: p.read_bytes() for p in sorted(data_dir.glob("*.json"))}


def _hide(client, item_id, index):
    return client.post(f"/api/wishlist/{item_id}/options/{index}/hide")


def test_hide_alternative_updates_detail(client):
    item_id = _setup(client)
    before = client.get(f"/api/wishlist/{item_id}").json()
    assert before["price_strip"]["best_price"] == 6000

    r = _hide(client, item_id, 2)
    assert r.status_code == 200 and r.json() == {"hidden_options": [2]}

    after = client.get(f"/api/wishlist/{item_id}").json()
    assert [o["index"] for o in after["report"]["options"]] == [0, 1]
    assert after["report"]["hidden_count"] == 1
    assert after["report"]["recommendation_hidden"] is False
    assert after["price_strip"]["best_price"] == 7000  # recomputed without the hidden one
    assert after["best_price"] == 7000
    # only the hidden list changed in the saved result
    saved = client.app.state.app.reports.get(item_id)
    assert saved.result.options[2].name == "alt2" and len(saved.result.options) == 3


def test_hide_original_is_rejected_and_file_unchanged(client, data_dir):
    item_id = _setup(client)
    before = _files(data_dir)
    r = _hide(client, item_id, 0)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_option"
    assert r.json()["error"]["message"] == texts.ERR_OPTION_CANNOT_HIDE
    assert _files(data_dir) == before


def test_bad_index_or_no_report_is_rejected(client, data_dir):
    item_id = _setup(client)
    before = _files(data_dir)
    for index in (3, -1, 99):
        r = _hide(client, item_id, index)
        assert r.status_code == 400 and r.json()["error"]["message"] == texts.ERR_OPTION_NOT_FOUND
    assert _files(data_dir) == before

    bare_id = _setup(client, with_report=False)
    before = _files(data_dir)
    r = _hide(client, bare_id, 1)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_option"
    assert _files(data_dir) == before


def test_unknown_item_and_non_int_index(client):
    assert _hide(client, "nope", 1).status_code == 404
    assert client.post("/api/wishlist/nope/options/show-all").status_code == 404
    item_id = _setup(client)
    r = client.post(f"/api/wishlist/{item_id}/options/abc/hide")
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"


def test_double_hide_keeps_one_entry_sorted(client):
    item_id = _setup(client)
    assert _hide(client, item_id, 2).json() == {"hidden_options": [2]}
    assert _hide(client, item_id, 2).json() == {"hidden_options": [2]}
    assert _hide(client, item_id, 1).json() == {"hidden_options": [1, 2]}
    assert client.app.state.app.reports.get(item_id).hidden_options == [1, 2]


def test_show_all_restores(client, data_dir):
    item_id = _setup(client)
    original = client.get(f"/api/wishlist/{item_id}").json()
    _hide(client, item_id, 1)
    _hide(client, item_id, 2)
    r = client.post(f"/api/wishlist/{item_id}/options/show-all")
    assert r.status_code == 200 and r.json() == {"hidden_options": []}
    assert client.get(f"/api/wishlist/{item_id}").json() == original

    # No report: answer is the same and no file is touched.
    bare_id = _setup(client, with_report=False)
    before = _files(data_dir)
    r = client.post(f"/api/wishlist/{bare_id}/options/show-all")
    assert r.json() == {"hidden_options": []}
    assert _files(data_dir) == before


def test_recommendation_hidden_flag(client):
    item_id = _setup(client)
    _hide(client, item_id, 1)
    report = client.get(f"/api/wishlist/{item_id}").json()["report"]
    assert report["recommendation_hidden"] is True and report["hidden_count"] == 1
    assert report["recommended_index"] == 1
    assert all(not o["is_recommended"] for o in report["options"])


def test_purchase_of_an_option_in_detail_and_list(client):
    item_id = _setup(client)
    detail = client.get(f"/api/wishlist/{item_id}").json()
    assert detail["purchase"] is None
    assert all(o["is_purchased"] is False for o in detail["report"]["options"])

    r = client.post(f"/api/wishlist/{item_id}/purchase", json={**PURCHASE, "option_index": 2})
    assert r.status_code == 201

    detail = client.get(f"/api/wishlist/{item_id}").json()
    purchase = detail["purchase"]
    assert purchase["product_name"] == "alt2" and purchase["option_index"] == 2
    assert purchase["store_name"] == "Shop" and purchase["purchased_on"] == "2026-01-02"
    assert purchase["product_link"] == "https://s.example/alt2"
    assert purchase["price_display"]
    assert [o["index"] for o in detail["report"]["options"] if o["is_purchased"]] == [2]

    listed = client.get("/api/wishlist").json()["items"][0]
    assert listed["purchase"]["product_name"] == "alt2"
    assert listed["purchase"]["price_display"] == purchase["price_display"]


def test_old_style_purchase_marks_the_original(client):
    item_id = _setup(client)
    assert client.post(f"/api/wishlist/{item_id}/purchase", json=PURCHASE).status_code == 201
    detail = client.get(f"/api/wishlist/{item_id}").json()
    assert detail["purchase"]["option_index"] is None
    assert detail["purchase"]["product_name"] == "Sony TV"
    assert [o["index"] for o in detail["report"]["options"] if o["is_purchased"]] == [0]


def test_not_purchased_items_have_no_purchase_in_list(client):
    _setup(client)
    assert client.get("/api/wishlist").json()["items"][0]["purchase"] is None
