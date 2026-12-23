"""Property test for compute_verdict.

**Validates: Requirements 6.4, 6.8, 6.9, 13.1, 13.2**
"""

from hypothesis import example, given, settings
from hypothesis import strategies as st

from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.verdict import compute_verdict


def make_option(price, confirmed) -> Option:
    return Option(
        name="x", is_original=False, price=price, store_name="s",
        store_link="https://example.com", price_checked_at=None,
        stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None, better_value=None, price_confirmed=confirmed,
    )


def make_report(pairs) -> SavedReport:
    return SavedReport(
        item_id="i", created_at="2026-01-01 10:00", language="en", cut_short=False,
        result=ResearchResult(
            options=[make_option(p, c) for p, c in pairs],
            shortfall_note=None, recommended_index=0, recommendation="ok",
        ),
    )


def reference_confirmed(pairs):
    # Confirmed: a price exists and it was not marked as unconfirmed.
    return [p for p, c in pairs if p is not None and c is not False]


def reference_verdict(prices, budget):
    low = min(prices)
    if low <= 0.85 * budget:
        return "good_moment"
    if low <= budget:
        return "at_budget"
    if low <= 1.10 * budget:
        return "close"
    return "wait"


option_pairs = st.tuples(
    st.one_of(st.none(), st.floats(min_value=0, max_value=1_000_000, allow_nan=False)),
    st.sampled_from([True, False, None]),
)
budgets = st.floats(min_value=1, max_value=100000, allow_nan=False)


def check(pairs, budget):
    info = compute_verdict(make_report(pairs), budget)
    prices = reference_confirmed(pairs)
    if not prices:
        assert info.verdict == "wait"
        assert info.reason_key == "reason_no_price"
        assert info.best_price is None
        assert info.best_option_index is None
    else:
        assert info.verdict == reference_verdict(prices, budget)
        assert info.best_price == min(prices)
        i = info.best_option_index
        assert i is not None
        assert pairs[i][0] == min(prices)
        assert pairs[i][1] is not False
    assert 0 <= info.progress <= 1


# Feature: shopping-dashboard-ui, Property 1: Verdict follows the rules
@settings(max_examples=200)
@given(st.lists(option_pairs, max_size=6), budgets)
@example([(850.0, True)], 1000.0)
@example([(1000.0, True)], 1000.0)
@example([(1100.0, True)], 1000.0)
@example([(1700.0, None)], 2000.0)
@example([(2000.0, None)], 2000.0)
@example([(2200.0, None)], 2000.0)
@example([(100.0, False), (900.0, True)], 1000.0)
@example([(0.0, True)], 1000.0)
def test_verdict_follows_the_rules(pairs, budget):
    check(pairs, budget)


@given(budgets)
def test_no_report_is_not_researched(budget):
    info = compute_verdict(None, budget)
    assert info.verdict == "not_researched"
    assert 0 <= info.progress <= 1
