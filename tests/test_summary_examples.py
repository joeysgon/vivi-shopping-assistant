"""Small example tests for summary.py."""

from datetime import date, datetime

from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.purchase_store import PurchaseRecord
from shopping_agent.report_store import SavedReport
from shopping_agent.summary import (
    home_summary,
    planning_items,
    purchased_summary,
    purchases_view,
    sort_items,
    worth_a_look,
)

NOW = datetime(2026, 12, 20, 12, 0)


def item(id, priority="Medium", created="2026-01-01 10:00", budget=1000, status="active", name=None):
    return WishlistItem(id=id, name=name or id, link="https://x.no", budget=budget,
                        priority=priority, status=status, created_at=created)


def option(price, confirmed=True, name="Opt", store="Shop"):
    return Option(name=name, is_original=True, price=price, store_name=store,
                  store_link="https://s.no", price_checked_at=None, stock_status=None,
                  delivery_info=None, pros=[], cons=[], why_consider=None,
                  better_value=None, price_confirmed=confirmed)


def report(item_id, *options, created="2026-12-19 10:00"):
    result = ResearchResult(options=list(options), shortfall_note=None,
                            recommended_index=0, recommendation="ok")
    return SavedReport(item_id=item_id, created_at=created, language="en",
                       cut_short=False, result=result)


def purchase(id, price, on, name="Thing", store="Shop", created="2026-01-01 10:00"):
    return PurchaseRecord(id=id, item_id="i" + id, product_name=name, store_name=store,
                          price=price, purchased_on=on, created_at=created)


def test_sort_by_priority_then_newest_and_input_untouched():
    items = [item("a", "Low", "2026-01-03 00:00"), item("b", "High", "2026-01-01 00:00"),
             item("c", "High", "2026-01-02 00:00"), item("d", "Medium", "2026-01-04 00:00")]
    before = list(items)
    assert [i.id for i in sort_items(items)] == ["c", "b", "d", "a"]
    assert items == before


def test_sort_by_created_newest_first():
    items = [item("a", created="2026-01-01 00:00"), item("b", created="2026-02-01 00:00")]
    assert [i.id for i in sort_items(items, by="created")] == ["b", "a"]
    assert sort_items([]) == []


def test_planning_items_limit_active_only_and_fields():
    items = [item("a", "Low"), item("b", "High"), item("c", "Medium"), item("d", "High"),
             item("p", "High", status="purchased")]
    reports = {"b": report("b", option(500), created="2026-12-01 10:00")}
    result = planning_items(items, reports, NOW)
    assert len(result) == 3
    assert "p" not in [r["id"] for r in result]
    first = next(r for r in result if r["id"] == "b")
    assert first["best_price"] == 500
    assert first["stale"] is True
    assert first["verdict"]["verdict"] == "good_moment"
    assert set(first["verdict"]) == {"verdict", "icon", "reason_key", "reason_values", "progress"}
    other = next(r for r in result if r["id"] == "d")
    assert other["verdict"]["verdict"] == "not_researched"
    assert other["report_created_at"] is None and other["stale"] is False
    assert planning_items([], {}, NOW) == []


def test_worth_a_look_picks_lowest_fitting_price_and_sorts():
    items = [item("a", "Low", budget=1000), item("b", "High", budget=1000),
             item("c", "High", budget=1000), item("p", "High", status="purchased"),
             item("n", "High", budget=100)]
    reports = {
        "a": report("a", option(500)),
        "b": report("b", option(900, name="X"), option(800, name="Y")),
        "c": report("c", option(600)),
        "p": report("p", option(1)),
        "n": report("n", option(500), option(50, confirmed=False)),
    }
    result = worth_a_look(items, reports)
    assert [e["item_id"] for e in result] == ["c", "b", "a"]
    best = result[1]
    assert best["price"] == 800 and best["option_name"] == "Y" and best["option_index"] == 1
    assert best["discount_percent"] == 20
    assert worth_a_look([], {}) == []


def test_purchased_summary_recent_and_year_total():
    ps = [purchase("1", 100, "2026-01-05"), purchase("2", 200, "2026-03-05"),
          purchase("3", 50, "2025-12-31"), purchase("4", 10, "2026-02-01")]
    result = purchased_summary(ps, date(2026, 6, 1))
    assert [r["id"] for r in result["recent"]] == ["2", "4", "1"]
    assert result["year"] == 2026 and result["year_total"] == 310
    assert result["currency"] == "NOK"
    empty = purchased_summary([], date(2026, 6, 1))
    assert empty["recent"] == [] and empty["year_total"] == 0


def test_home_summary_keys_and_has_items():
    assert list(home_summary([], {}, [], NOW)) == ["worth_a_look", "planning", "purchased", "has_items"]
    assert home_summary([], {}, [], NOW)["has_items"] is False
    assert home_summary([item("a")], {}, [], NOW)["has_items"] is True


def test_purchases_view_filters_totals_and_stores():
    ps = [purchase("1", 100, "2026-01-05", name="Red Phone", store="Elkjop"),
          purchase("2", 200, "2025-03-05", name="phone case", store="elkjop"),
          purchase("3", 50, "2026-02-01", name="Lamp", store="Komplett")]
    all_view = purchases_view(ps)
    assert [r["id"] for r in all_view["records"]] == ["3", "1", "2"]
    assert all_view["totals_by_year"] == {"2026": 150, "2025": 200}
    assert all_view["stores"] == ["Elkjop", "Komplett", "elkjop"]
    view = purchases_view(ps, search="PHONE", store="ELKJOP")
    assert [r["id"] for r in view["records"]] == ["1", "2"]
    assert view["totals_by_year"] == {"2026": 100, "2025": 200}
    assert view["stores"] == all_view["stores"]
    empty = purchases_view([])
    assert empty == {"records": [], "totals_by_year": {}, "stores": []}
