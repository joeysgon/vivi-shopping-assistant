"""Property test for the purchases view (filters, order, totals)."""

import math
from datetime import date, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.purchase_store import PurchaseRecord
from shopping_agent.summary import purchases_view

_ALPHABET = "abcABCæøåÆØÅ eE1-"
_text = st.text(alphabet=_ALPHABET, min_size=1, max_size=8).map(str.strip).filter(bool)
_dates = st.dates(min_value=date(2018, 1, 1), max_value=date(2026, 12, 31)).map(
    lambda d: d.isoformat()
)
_created = st.datetimes(min_value=datetime(2018, 1, 1), max_value=datetime(2026, 12, 31)).map(
    lambda d: d.strftime("%Y-%m-%d %H:%M")
)


@st.composite
def _record(draw, index):
    return PurchaseRecord(
        id=f"p{index}",
        item_id=f"i{index}",
        product_name=draw(_text),
        store_name=draw(_text),
        price=draw(st.floats(min_value=0.01, max_value=100000, allow_nan=False)),
        purchased_on=draw(_dates),
        created_at=draw(_created),
    )


@st.composite
def _scenario(draw):
    n = draw(st.integers(0, 12))
    records = [draw(_record(i)) for i in range(n)]
    names = [r.product_name for r in records]
    stores = [r.store_name for r in records]
    search_options = [st.just(""), _text]
    store_options = [st.just(""), _text]
    if records:
        name = draw(st.sampled_from(names))
        a = draw(st.integers(0, len(name)))
        b = draw(st.integers(a, len(name)))
        sub = name[a:b]
        search_options.append(st.sampled_from([sub, sub.swapcase(), sub.upper(), sub.lower()]))
        store_options.append(
            st.sampled_from(stores).flatmap(lambda s: st.sampled_from([s, s.upper(), s.lower()]))
        )
    return records, draw(st.one_of(search_options)), draw(st.one_of(store_options))


# Feature: shopping-dashboard-ui, Property 7: Purchases view filters, order and totals
# **Validates: Requirements 9.3**
@settings(max_examples=200, deadline=None)
@given(_scenario())
def test_purchases_view_filters_order_and_totals(scenario):
    records, search, store = scenario
    view = purchases_view(records, search, store)
    text, store_name = search.strip().lower(), store.strip().lower()

    expected_ids = {
        r.id
        for r in records
        if text in r.product_name.lower() and (not store_name or r.store_name.lower() == store_name)
    }
    returned = view["records"]
    returned_ids = [r["id"] for r in returned]

    # Every returned record matches; nothing matching is dropped.
    for r in returned:
        assert text in r["product_name"].lower()
        assert not store_name or r["store_name"].lower() == store_name
    assert len(returned_ids) == len(set(returned_ids))
    assert set(returned_ids) == expected_ids

    # Newest first.
    keys = [(r["purchased_on"], r["created_at"]) for r in returned]
    assert keys == sorted(keys, reverse=True)

    # Totals per year.
    years = {r["purchased_on"][:4] for r in returned}
    assert set(view["totals_by_year"]) == years
    for year in years:
        expected = sum(r["price"] for r in returned if r["purchased_on"][:4] == year)
        assert math.isclose(view["totals_by_year"][year], expected, rel_tol=1e-9, abs_tol=1e-6)

    # Store list covers all purchases, sorted and distinct.
    assert view["stores"] == sorted({r.store_name for r in records})
