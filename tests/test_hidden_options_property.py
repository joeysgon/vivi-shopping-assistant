"""Property test: hidden options are ignored by the verdict, Worth a look and purchase defaults."""

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report import effective_price
from shopping_agent.report_store import SavedReport
from shopping_agent.summary import worth_a_look
from shopping_agent.verdict import compute_verdict
from shopping_agent.web.app import create_app

_names = st.text(min_size=1, max_size=15)
_prices = st.one_of(
    st.none(),
    st.floats(min_value=0, max_value=10_000, allow_nan=False, allow_infinity=False),
)


@st.composite
def _scenario(draw):
    count = draw(st.integers(min_value=1, max_value=6))
    original = draw(st.integers(min_value=0, max_value=count - 1))
    options = [
        Option(
            name=draw(_names), is_original=(i == original), price=draw(_prices),
            store_name=draw(_names), store_link="https://shop.example/x",
            price_checked_at=None, stock_status=None, delivery_info=None,
            pros=[], cons=[], why_consider=None, better_value=None,
            price_confirmed=draw(st.sampled_from([True, False, None])),
        )
        for i in range(count)
    ]
    # Hidden indexes may be out of range or negative; duplicates are allowed.
    hidden = draw(st.lists(st.integers(min_value=-3, max_value=count + 3), max_size=10))
    budget = draw(st.floats(min_value=0.01, max_value=10_000,
                            allow_nan=False, allow_infinity=False))
    return options, hidden, budget


def _report(options, hidden, item_id="a"):
    result = ResearchResult(options=options, shortfall_note=None,
                            recommended_index=0, recommendation="Buy.")
    return SavedReport(item_id=item_id, created_at="2026-01-01 10:00", language="en",
                       cut_short=False, result=result, hidden_options=hidden)


# Feature: vivi-ui-update, Property 1: Hidden options are ignored by the numbers
# **Validates: Requirements 1.5, 1.6, 1.7, 1.8, 5.8**
@settings(max_examples=100, deadline=None, suppress_health_check=list(HealthCheck))
@given(_scenario())
def test_hidden_options_are_ignored_by_the_numbers(scenario):
    options, hidden, budget = scenario
    hidden_set = set(hidden)
    visible = [(i, o) for i, o in enumerate(options) if i not in hidden_set]
    visible_confirmed = [
        (i, effective_price(o)) for i, o in visible if effective_price(o) is not None
    ]

    # 1. Verdict equals the verdict of a copy with the hidden options removed.
    full = _report(options, hidden)
    removed = _report([o for _, o in visible], []) if visible else None
    got = compute_verdict(full, budget)
    if removed is None:
        assert (got.verdict, got.reason_key, got.best_price) == ("wait", "reason_no_price", None)
        assert got.best_option_index is None
    else:
        want = compute_verdict(removed, budget)
        assert got.verdict == want.verdict
        assert got.best_price == want.best_price
        assert got.progress == want.progress
        assert got.reason_key == want.reason_key
        assert got.reason_values == want.reason_values
        if want.best_option_index is None:
            assert got.best_option_index is None
        else:
            assert got.best_option_index == visible[want.best_option_index][0]

    # 2. All confirmed options hidden: wait / reason_no_price.
    if not visible_confirmed:
        assert got.verdict == "wait" and got.reason_key == "reason_no_price"
        assert got.best_price is None and got.best_option_index is None

    # 3. Worth a look lists the item only for a visible confirmed price within budget.
    item = WishlistItem(id="a", name="Thing", link="http://x", budget=budget,
                        created_at="2026-01-01T10:00:00")
    entries = worth_a_look([item], {"a": full})
    fitting = [(i, p) for i, p in visible_confirmed if p <= budget]
    if not fitting:
        assert entries == []
    else:
        assert len(entries) == 1
        entry = entries[0]
        assert entry["option_index"] in {i for i, _ in visible}
        assert entry["option_index"] not in hidden_set
        assert entry["price"] == min(p for _, p in fitting)
        assert entry["option_name"] == options[entry["option_index"]].name
        assert effective_price(options[entry["option_index"]]) == entry["price"]

    # 4. Purchase defaults come from the cheapest visible confirmed option.
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        cfg = Settings(aws_region="eu-central-1", model_id="m",
                       wishlist_path=data_dir / "wishlist.json")
        app = create_app(cfg, data_dir=data_dir)
        state = app.state.app
        saved = state.wishlist.add(name="Thing", link="https://x.example/p",
                                   budget=1000.0, priority="Medium")
        state.reports.save(_report(options, hidden, item_id=saved.id))
        response = TestClient(app).get(f"/api/wishlist/{saved.id}/purchase-defaults")
        assert response.status_code == 200
        body = response.json()
        if not visible_confirmed:
            assert body["store_name"] == "" and body["price"] is None
        else:
            index, price = min(visible_confirmed, key=lambda pair: pair[1])
            assert body["price"] == price
            assert body["store_name"] == options[index].store_name
