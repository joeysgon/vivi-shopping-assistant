"""Property test for budget fit.

Validates: Requirements 4.6, 5.2, 5.3, 5.4
"""

from hypothesis import given, settings, strategies as st

from shopping_agent.report import budget_fit

# Feature: shopping-assistant-mvp, Property 5: Budget fit is correct

SETTINGS = settings(max_examples=200, deadline=None)

prices = st.floats(min_value=0, max_value=1e9, allow_nan=False, allow_infinity=False)
budgets = st.floats(
    min_value=0, max_value=1e9, allow_nan=False, allow_infinity=False, exclude_min=True
)


@SETTINGS
@given(price=st.one_of(st.none(), prices), budget=budgets)
def test_budget_fit_is_correct(price, budget):
    result = budget_fit(price, budget)
    if price is None:
        assert result == "unknown"
    elif price <= budget:
        assert result == "yes"
    else:
        assert result == "no"


@SETTINGS
@given(budget=budgets)
def test_budget_fit_boundary_price_equals_budget(budget):
    assert budget_fit(budget, budget) == "yes"
