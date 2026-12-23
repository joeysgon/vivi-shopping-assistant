"""Boundary examples for verdict.py."""

from datetime import datetime

from shopping_agent import ui_texts
from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import SavedReport
from shopping_agent.verdict import (
    ICONS,
    compute_verdict,
    confirmed_prices,
    is_stale,
    report_age_days,
)

BUDGET = 1000.0


def option(price, confirmed=True, original=False):
    return Option(
        name="x", is_original=original, price=price, store_name="s", store_link="http://s",
        price_checked_at=None, stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None, better_value=None, price_confirmed=confirmed,
    )


def report(*options):
    result = ResearchResult(
        options=list(options), shortfall_note=None, recommended_index=0, recommendation="r"
    )
    return SavedReport(
        item_id="a", created_at="2026-01-01 10:00", language="en", cut_short=False, result=result
    )


def test_no_report():
    info = compute_verdict(None, BUDGET)
    assert info.verdict == "not_researched"
    assert info.progress == 0 and info.reason_key == "reason_not_researched"


def test_boundaries():
    assert compute_verdict(report(option(850.0)), BUDGET).verdict == "good_moment"
    assert compute_verdict(report(option(850.01)), BUDGET).verdict == "at_budget"
    assert compute_verdict(report(option(1000.0)), BUDGET).verdict == "at_budget"
    assert compute_verdict(report(option(1000.01)), BUDGET).verdict == "close"
    assert compute_verdict(report(option(1100.0)), BUDGET).verdict == "close"
    assert compute_verdict(report(option(1100.01)), BUDGET).verdict == "wait"


def test_percent_and_progress():
    good = compute_verdict(report(option(800.0)), BUDGET)
    assert good.reason_values == {"percent": 20} and good.progress == 1.0
    wait = compute_verdict(report(option(1250.0)), BUDGET)
    assert wait.reason_key == "reason_wait" and wait.reason_values == {"percent": 25}
    assert wait.progress == 0.8


def test_no_confirmed_price():
    info = compute_verdict(report(option(None), option(500.0, confirmed=False)), BUDGET)
    assert info.verdict == "wait" and info.reason_key == "reason_no_price"
    assert info.best_price is None and info.progress == 0.0


def test_unconfirmed_price_ignored_and_lowest_chosen():
    rep = report(option(900.0), option(100.0, confirmed=False), option(700.0))
    assert confirmed_prices(rep.result) == [(0, 900.0), (2, 700.0)]
    info = compute_verdict(rep, BUDGET)
    assert info.best_price == 700.0 and info.best_option_index == 2


def test_icons_match_ui_texts():
    for verdict, icon in ICONS.items():
        assert ui_texts.EN_UI[f"verdict_icon_{verdict}"] == icon


def test_stale_boundary():
    now = datetime(2026, 1, 5, 10, 0)
    assert not is_stale("2026-01-02 10:00", now)  # exactly 3 days
    assert is_stale("2026-01-01 10:00", now)  # 4 days


def test_age_never_negative_and_bad_date():
    now = datetime(2026, 1, 1, 10, 0)
    assert report_age_days("2026-02-01 10:00", now) == 0
    assert report_age_days("garbage", now) == 0
    assert not is_stale("garbage", now)
