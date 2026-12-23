"""Shared test setup."""

import pytest

from shopping_agent import texts, tools


@pytest.fixture(autouse=True)
def _reset_research_budget():
    """Every test gets a fresh, not-started budget with default limits."""
    def reset():
        budget = tools.research_budget
        budget.max_seconds, budget.max_page_reads, budget.max_searches = 360, 20, 25
        budget.started_at = None
        budget.page_reads = budget.searches = 0
        budget.cut_short = False
        budget.on_progress = None

    reset()
    yield
    reset()


@pytest.fixture(autouse=True)
def _reset_language():
    """Every test starts and ends in English, so language changes never leak."""
    texts.set_language("en")
    yield
    texts.set_language("en")
