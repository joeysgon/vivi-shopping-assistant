"""Property test: the product recorded by a purchase is the chosen option."""

import tempfile
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.web.app import create_app

_schemes = st.sampled_from(["https://", "http://", "ftp://", "javascript:", ""])
_links = st.builds(
    lambda scheme, rest: scheme + rest,
    _schemes,
    st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20),
)
_names = st.text(min_size=1, max_size=30)
_prices = st.one_of(
    st.none(),
    st.floats(min_value=0, max_value=1_000_000, allow_nan=False, allow_infinity=False),
)


@st.composite
def _options(draw):
    count = draw(st.integers(min_value=1, max_value=6))
    original = draw(st.integers(min_value=0, max_value=count - 1))
    options = []
    for i in range(count):
        options.append(Option(
            name=draw(_names), is_original=(i == original), price=draw(_prices),
            store_name=draw(_names), store_link=draw(_links),
            price_checked_at=None, stock_status=None, delivery_info=None,
            pros=[], cons=[], why_consider=None, better_value=None,
            price_confirmed=draw(st.sampled_from([True, False, None])),
        ))
    return options


@st.composite
def _scenario(draw):
    options = draw(_options())
    n = len(options)
    hidden = draw(st.sets(st.integers(min_value=0, max_value=n - 1)))
    index = draw(st.integers(min_value=-2, max_value=n + 1))
    store = draw(st.text(min_size=1, max_size=20).filter(lambda s: s.strip() != ""))
    price = draw(st.floats(min_value=0.01, max_value=1_000_000,
                           allow_nan=False, allow_infinity=False))
    return options, sorted(hidden), index, store, price


def _snapshot(data_dir: Path):
    files = ("wishlist.json", "purchases.json")
    return {f: (data_dir / f).read_bytes() if (data_dir / f).exists() else None
            for f in files}


# Feature: vivi-ui-update, Property 3: The recorded product is the chosen option
# **Validates: Requirements 5.3, 5.4, 5.5, 5.7**
@settings(max_examples=100, deadline=None,
          suppress_health_check=list(HealthCheck))
@given(_scenario())
def test_recorded_product_is_the_chosen_option(scenario):
    options, hidden, index, store, price = scenario
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        app_settings = Settings(aws_region="eu-central-1", model_id="m",
                                wishlist_path=data_dir / "wishlist.json")
        app = create_app(app_settings, data_dir=data_dir)
        state = app.state.app
        client = TestClient(app)

        item = state.wishlist.add(name="Printer", link="https://x.example/p",
                                  budget=1000.0, priority="Medium")
        result = ResearchResult(options=options, shortfall_note=None,
                                recommended_index=0, recommendation="Buy.")
        state.reports.save(SavedReport(
            item_id=item.id, language="en", cut_short=False, result=result,
            created_at="2026-01-01 10:00", hidden_options=hidden))

        body = {"store_name": store, "price": price,
                "purchased_on": date.today().isoformat(), "option_index": index}
        # The browser never sends a product name or link.
        assert set(body) == {"store_name", "price", "purchased_on", "option_index"}

        before = _snapshot(data_dir)
        res = client.post(f"/api/wishlist/{item.id}/purchase", json=body)

        if 0 <= index < len(options) and index not in hidden:
            assert res.status_code == 201, res.text
            data = res.json()
            chosen = options[index]
            link = chosen.store_link
            assert data["product_name"] == chosen.name
            assert data["product_link"] == (
                link if link.startswith(("http://", "https://")) else None)
            assert data["option_index"] == index
            assert data["store_name"] == store.strip()
            assert data["price"] == price
            assert state.wishlist.get_by_id(item.id).status == "purchased"
            saved = state.purchases.all()
            assert len(saved) == 1
            assert saved[0].product_name == chosen.name
            assert saved[0].option_index == index
            assert saved[0].product_link == data["product_link"]
        else:
            assert res.status_code == 422
            assert res.json()["error"]["code"] == "invalid_option"
            assert _snapshot(data_dir) == before
            assert state.wishlist.get_by_id(item.id).status == "active"
