"""Verdict, progress and staleness for a wishlist item. Plain functions, no AI."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from shopping_agent.models import Option, ResearchResult
from shopping_agent.report import effective_price
from shopping_agent.report_store import SavedReport

Verdict = Literal["good_moment", "at_budget", "close", "wait", "not_researched"]

# Same symbols as the verdict_icon_* texts in ui_texts.py.
ICONS = {
    "good_moment": "★",
    "at_budget": "✓",
    "close": "≈",
    "wait": "…",
    "not_researched": "○",
}

STALE_AFTER_DAYS = 3
DATE_FORMAT = "%Y-%m-%d %H:%M"


@dataclass
class VerdictInfo:
    verdict: Verdict
    icon: str
    best_price: float | None
    best_option_index: int | None
    reason_key: str  # key in ui_texts, e.g. "reason_good_moment"
    reason_values: dict = field(default_factory=dict)
    progress: float = 0.0  # 0..1


def visible_options(report) -> list[tuple[int, Option]]:
    """(index, option) pairs of a saved report, without the hidden ones.

    The index always refers to report.result.options. Hidden indexes that
    do not exist are ignored.
    """
    hidden = set(report.hidden_options)
    return [(i, o) for i, o in enumerate(report.result.options) if i not in hidden]


def confirmed_prices(result: ResearchResult, hidden=()) -> list[tuple[int, float]]:
    """(option index, price) for visible options whose price is confirmed.

    `hidden` is a collection of option indexes to skip (default: none).
    """
    hidden = set(hidden)
    found = []
    for index, option in enumerate(result.options):
        if index in hidden:
            continue
        price = effective_price(option)
        if price is not None:
            found.append((index, price))
    return found


def compute_verdict(report: SavedReport | None, budget: float) -> VerdictInfo:
    """Decide the verdict from the lowest confirmed price and the budget."""
    if report is None:
        return VerdictInfo("not_researched", ICONS["not_researched"], None, None,
                           "reason_not_researched", {}, 0.0)

    prices = confirmed_prices(report.result, report.hidden_options)
    if not prices:
        return VerdictInfo("wait", ICONS["wait"], None, None, "reason_no_price", {}, 0.0)

    # Lowest price wins; on a tie the first option is kept.
    index, price = min(prices, key=lambda pair: pair[1])
    # Progress: 1.0 when the price fits, smaller the further above budget.
    progress = min(1.0, budget / price) if price > 0 else 1.0
    progress = max(0.0, progress)

    if price <= 0.85 * budget:
        verdict, key = "good_moment", "reason_good_moment"
        values = {"percent": round((1 - price / budget) * 100)}
    elif price <= budget:
        verdict, key, values = "at_budget", "reason_at_budget", {}
    elif price <= 1.10 * budget:
        verdict, key = "close", "reason_close"
        values = {"percent": round((price / budget - 1) * 100)}
    else:
        verdict, key = "wait", "reason_wait"
        values = {"percent": round((price / budget - 1) * 100)}
    return VerdictInfo(verdict, ICONS[verdict], price, index, key, values, progress)


def report_age_days(created_at: str, now: datetime) -> int:
    """Whole days since the report was made. Never negative; bad dates give 0."""
    try:
        created = datetime.strptime(created_at, DATE_FORMAT)
    except (ValueError, TypeError):
        return 0
    return max(0, (now - created).days)


def is_stale(created_at: str, now: datetime) -> bool:
    """True when the report is more than 3 whole days old."""
    return report_age_days(created_at, now) > STALE_AFTER_DAYS
