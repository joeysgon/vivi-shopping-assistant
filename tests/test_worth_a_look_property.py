"""Property test for worth_a_look (shopping-dashboard-ui)."""

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report_store import SavedReport
from shopping_agent.summary import worth_a_look

RANK = {"High": 0, "Medium": 1, "Low": 2}

prices = st.one_of(st.none(), st.floats(min_value=0, max_value=10000, allow_nan=False))
budgets = st.floats(min_value=0.01, max_value=10000, allow_nan=False)


@st.composite
def options(draw):
    return Option(
        name=draw(st.text(min_size=1, max_size=5)),
        is_original=draw(st.booleans()),
        price=draw(prices),
        store_name="Shop",
        store_link="https://example.com",
        price_checked_at=None,
        stock_status=None,
        delivery_info=None,
        pros=[],
        cons=[],
        why_consider=None,
        better_value=None,
        price_confirmed=draw(st.sampled_from([True, False, None])),
    )


@st.composite
def scenarios(draw):
    n = draw(st.integers(min_value=0, max_value=8))
    items, reports = [], {}
    for i in range(n):
        items.append(
            WishlistItem(
                id=f"id{i}",
                name=draw(st.text(min_size=1, max_size=5)),
                link="https://example.com",
                budget=draw(budgets),
                priority=draw(st.sampled_from(["Low", "Medium", "High"])),
                status=draw(st.sampled_from(["active", "purchased"])),
                created_at="2026-01-01 10:00",
            )
        )
        if draw(st.booleans()):
            opts = draw(st.lists(options(), min_size=0, max_size=5))
            reports[f"id{i}"] = SavedReport(
                item_id=f"id{i}",
                created_at="2026-01-02 10:00",
                language="en",
                cut_short=False,
                result=ResearchResult(
                    options=opts, shortfall_note=None, recommended_index=0, recommendation="x"
                ),
            )
    return items, reports


def confirmed(option):
    return option.price is not None and option.price_confirmed is not False


# Feature: shopping-dashboard-ui, Property 2: Worth a look selection and order
# **Validates: Requirements 6.3, 6.11, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**
@settings(max_examples=200, deadline=None)
@given(scenarios())
def test_worth_a_look_selection_and_order(data):
    items, reports = data
    entries = worth_a_look(items, reports)

    # Reference: which items should be listed, and their lowest fitting price.
    expected = {}
    for item in items:
        report = reports.get(item.id)
        if item.status != "active" or report is None:
            continue
        fits = [o.price for o in report.result.options if confirmed(o) and o.price <= item.budget]
        if fits:
            expected[item.id] = min(fits)

    ids = [e["item_id"] for e in entries]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(expected)

    by_id = {i.id: i for i in items}
    for e in entries:
        item = by_id[e["item_id"]]
        assert item.status == "active"
        assert e["price"] == expected[item.id]
        option = reports[item.id].result.options[e["option_index"]]
        assert confirmed(option)
        assert option.price == e["price"]
        assert e["price"] <= item.budget

    keys = [(RANK[e["priority"]], -(1 - e["price"] / by_id[e["item_id"]].budget)) for e in entries]
    assert keys == sorted(keys)
