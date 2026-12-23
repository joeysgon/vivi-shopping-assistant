"""Property test for the home summary (limits, ordering, yearly total)."""

from datetime import date, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.models import WishlistItem
from shopping_agent.purchase_store import PurchaseRecord
from shopping_agent.summary import home_summary

NOW = datetime(2026, 6, 15, 12, 0)

items_st = st.lists(
    st.builds(
        WishlistItem,
        name=st.text(min_size=1, max_size=10),
        link=st.just("https://x.no"),
        budget=st.integers(min_value=1, max_value=100000),
        priority=st.sampled_from(["High", "Medium", "Low"]),
        status=st.sampled_from(["active", "purchased"]),
        created_at=st.datetimes(
            min_value=datetime(2024, 1, 1), max_value=datetime(2026, 12, 31)
        ).map(lambda d: d.strftime("%Y-%m-%d %H:%M")),
    ).map(lambda i: i),
    max_size=10,
)

purchases_st = st.lists(
    st.builds(
        PurchaseRecord,
        item_id=st.text(min_size=1, max_size=5),
        product_name=st.text(min_size=1, max_size=10),
        store_name=st.text(min_size=1, max_size=10),
        price=st.integers(min_value=1, max_value=1_000_000).map(lambda n: n / 100),
        purchased_on=st.dates(min_value=date(2023, 1, 1), max_value=date(2027, 12, 31)).map(
            lambda d: d.isoformat()
        ),
        created_at=st.datetimes(
            min_value=datetime(2023, 1, 1), max_value=datetime(2027, 12, 31)
        ).map(lambda d: d.strftime("%Y-%m-%d %H:%M")),
    ),
    max_size=12,
).map(lambda ps: [p.model_copy(update={"id": f"p{n}"}) for n, p in enumerate(ps)])


# Feature: shopping-dashboard-ui, Property 3: Home summary limits and totals
# **Validates: Requirements 2.3, 8.1, 8.2, 8.3, 8.4**
@settings(max_examples=200, deadline=None)
@given(items=items_st, purchases=purchases_st)
def test_home_summary_limits_and_totals(items, purchases):
    items = [i.model_copy(update={"id": f"i{n}"}) for n, i in enumerate(items)]
    summary = home_summary(items, {}, purchases, NOW)

    assert list(summary) == ["worth_a_look", "planning", "purchased", "has_items"]
    assert summary["has_items"] is (len(items) > 0)

    active_ids = {i.id for i in items if i.status == "active"}
    planning = summary["planning"]
    assert len(planning) <= 3
    assert len(planning) == min(3, len(active_ids))
    for entry in planning:
        assert entry["id"] in active_ids
        assert entry["name"]
        assert entry["budget"] > 0
        assert entry["verdict"]["verdict"]

    purchased = summary["purchased"]
    recent = purchased["recent"]
    assert len(recent) == min(3, len(purchases))
    keys = [(r["purchased_on"], r["created_at"]) for r in recent]
    assert keys == sorted(keys, reverse=True)
    all_keys = sorted(((p.purchased_on, p.created_at) for p in purchases), reverse=True)
    assert keys == all_keys[:3]

    expected = sum(p.price for p in purchases if p.purchased_on.startswith(str(NOW.year)))
    assert purchased["year"] == NOW.year
    assert abs(purchased["year_total"] - expected) < 1e-6
