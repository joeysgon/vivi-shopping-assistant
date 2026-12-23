"""Examples: hidden options are ignored by the verdict, prices, Worth a look and chat."""

import json

from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report_store import SavedReport
from shopping_agent.summary import planning_items, worth_a_look
from shopping_agent.verdict import compute_verdict, confirmed_prices, visible_options
from shopping_agent.web.chat import build_context
from datetime import datetime


def option(name, price, original=False):
    return Option(
        name=name, is_original=original, price=price, store_name="s", store_link="http://s",
        price_checked_at=None, stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None, better_value=None, price_confirmed=price is not None,
    )


def report(options, hidden=None, recommended=0):
    result = ResearchResult(
        options=options, shortfall_note=None, recommended_index=recommended,
        recommendation="Buy something",
    )
    extra = {} if hidden is None else {"hidden_options": hidden}
    return SavedReport(
        item_id="a", created_at="2026-01-01 10:00", language="en", cut_short=False,
        result=result, **extra,
    )


def item(budget=1000.0):
    return WishlistItem(
        id="a", name="Thing", link="http://x", budget=budget, created_at="2026-01-01T10:00:00"
    )


# Original 1200, alternatives 900 (index 1) and 1000 (index 2).
def three():
    return [option("Orig", 1200.0, True), option("Cheap", 900.0), option("Mid", 1000.0)]


def test_defaults_to_empty_list():
    assert report(three()).hidden_options == []


def test_old_json_without_field_loads():
    data = report(three()).model_dump(mode="json")
    del data["hidden_options"]
    loaded = SavedReport.model_validate(json.loads(json.dumps(data)))
    assert loaded.hidden_options == []


def test_visible_options_keeps_original_indexes_and_ignores_bad_ones():
    r = report(three(), hidden=[1, 7, -3])
    assert [(i, o.name) for i, o in visible_options(r)] == [(0, "Orig"), (2, "Mid")]


def test_confirmed_prices_skips_hidden_and_stays_compatible():
    r = report(three(), hidden=[1])
    assert confirmed_prices(r.result) == [(0, 1200.0), (1, 900.0), (2, 1000.0)]
    assert confirmed_prices(r.result, r.hidden_options) == [(0, 1200.0), (2, 1000.0)]


def test_verdict_ignores_hidden_option_and_keeps_index():
    info = compute_verdict(report(three(), hidden=[1]), 1000.0)
    assert (info.best_price, info.best_option_index, info.verdict) == (1000.0, 2, "at_budget")


def test_all_priced_options_hidden_gives_wait_no_price():
    info = compute_verdict(report(three(), hidden=[0, 1, 2]), 1000.0)
    assert info.verdict == "wait" and info.reason_key == "reason_no_price"
    assert info.best_price is None and info.best_option_index is None


def test_planning_best_price_ignores_hidden():
    r = report(three(), hidden=[1])
    (entry,) = planning_items([item()], {"a": r}, datetime(2026, 1, 2))
    assert entry["best_price"] == 1000.0


def test_worth_a_look_ignores_hidden():
    (entry,) = worth_a_look([item()], {"a": report(three(), hidden=[1])})
    assert (entry["option_index"], entry["price"]) == (2, 1000.0)
    assert worth_a_look([item()], {"a": report(three(), hidden=[1, 2])}) == []


def test_chat_context_leaves_hidden_option_out():
    r = report(three(), hidden=[1], recommended=1)
    text = build_context([item()], {"a": r}, [])
    assert "Cheap" not in text and "Mid" in text and "Orig" in text
    assert "Buy something" not in text  # recommended option is hidden
