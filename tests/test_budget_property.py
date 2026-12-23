"""Property test for ResearchBudget limits."""

from hypothesis import given, settings, strategies as st

from shopping_agent import tools
from shopping_agent.tools import ResearchBudget


# Feature: shopping-assistant-mvp, Property 12: Budget limits hold
# **Validates: Requirements 16.2, 16.3**
@settings(max_examples=200)
@given(
    max_reads=st.integers(0, 30),
    max_searches=st.integers(0, 30),
    calls=st.lists(st.sampled_from(["read", "search"]), max_size=80),
)
def test_budget_limits_hold(max_reads, max_searches, calls):
    budget = ResearchBudget(max_seconds=1e9, max_page_reads=max_reads, max_searches=max_searches)
    budget.start()
    limits = {"read": max_reads, "search": max_searches}
    allowed = {"read": 0, "search": 0}
    exceeded = False
    for kind in calls:
        result = budget.allow(kind)
        if allowed[kind] < limits[kind]:
            assert result is True
            allowed[kind] += 1
        else:
            assert result is False
            exceeded = True
            assert budget.cut_short is True
        if not exceeded:
            assert budget.cut_short is False
    assert allowed["read"] <= max_reads
    assert allowed["search"] <= max_searches
    assert budget.cut_short == exceeded


def test_budget_time_limit_with_fake_clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(tools.time, "monotonic", lambda: now[0])
    budget = ResearchBudget(max_seconds=60, max_page_reads=10, max_searches=10)
    budget.start()
    assert budget.allow("search") is True
    assert budget.cut_short is False
    now[0] += 60
    assert budget.allow("read") is False
    assert budget.cut_short is True
    assert budget.allow("search") is False
