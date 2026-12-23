"""Property test: option blocks in the item answer show only confirmed prices."""

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report import budget_fit, effective_price
from shopping_agent.report_store import SavedReport
from shopping_agent.web.app import create_app

FIELDS = {
    "index", "name", "is_original", "price_display", "price_label", "budget_fit",
    "store_name", "store_link", "pros", "cons", "why_consider", "better_value",
    "stock_status", "delivery_info", "is_recommended", "is_purchased",
}

_text = st.text(max_size=30)
_link = st.one_of(
    st.builds(lambda s: "https://" + s, _text),
    st.builds(lambda s: "http://" + s, _text),
    st.builds(lambda s: "ftp://" + s, _text),
    st.builds(lambda s: "javascript:" + s, _text),
    st.just(""),
    _text,
)
_option = st.builds(
    Option,
    name=_text,
    is_original=st.booleans(),
    price=st.one_of(st.none(), st.floats(min_value=0, max_value=1e7, allow_nan=False)),
    store_name=_text,
    store_link=_link,
    price_checked_at=st.one_of(st.none(), st.just("2026-01-01 10:00")),
    stock_status=st.one_of(st.none(), _text),
    delivery_info=st.one_of(st.none(), _text),
    pros=st.lists(_text, max_size=3),
    cons=st.lists(_text, max_size=3),
    why_consider=st.one_of(st.none(), _text),
    better_value=st.one_of(st.none(), st.booleans()),
    price_confirmed=st.one_of(st.none(), st.booleans()),
)


# Feature: shopping-dashboard-ui, Property 9: Option blocks show only confirmed prices with labels
# **Validates: Requirements 3.2, 4.4, 15.6**
@settings(max_examples=100, deadline=None)
@given(
    options=st.lists(_option, min_size=1, max_size=5),
    budget=st.integers(min_value=1, max_value=1_000_000),
    recommended=st.integers(min_value=0, max_value=10),
)
def test_option_blocks_show_only_confirmed_prices(options, budget, recommended):
    recommended %= len(options)
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        cfg = Settings(aws_region="eu-central-1", model_id="m",
                       wishlist_path=data_dir / "wishlist.json")
        client = TestClient(create_app(cfg, data_dir=data_dir))
        created = client.post("/api/wishlist", json={
            "name": "Thing", "link": "https://shop.example/x", "budget": budget})
        assert created.status_code == 201
        item_id = created.json()["id"]
        result = ResearchResult(options=options, shortfall_note=None,
                                recommended_index=recommended, recommendation="Ok.")
        client.app.state.app.reports.save(SavedReport(
            item_id=item_id, created_at="2026-01-02 10:00", language="en",
            cut_short=False, result=result))

        response = client.get(f"/api/wishlist/{item_id}")
        assert response.status_code == 200
        body = response.json()
        item_budget = body["budget"]
        blocks = body["report"]["options"]
        assert len(blocks) == len(options)

        for i, (option, block) in enumerate(zip(options, blocks)):
            assert set(block) == FIELDS
            assert block["index"] == i
            assert block["is_recommended"] == (i == recommended)
            hidden = option.price is None or option.price_confirmed is False
            if hidden:
                assert block["price_display"] is None
                assert block["price_label"]["kind"] == "not_confirmed"
            else:
                assert block["price_display"]
                assert block["price_label"]["kind"] == "checked"
                assert block["price_label"].get("at") == option.price_checked_at
            assert block["budget_fit"] == budget_fit(effective_price(option), item_budget)
            link = option.store_link
            if link.startswith(("http://", "https://")):
                assert block["store_link"] == link
            else:
                assert block["store_link"] is None
