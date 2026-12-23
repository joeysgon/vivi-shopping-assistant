"""Property test for ReportStore round trips."""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import ReportStore, SavedReport

text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=30)
norw = st.sampled_from(["Blåbær", "Øl på flaske", "Kjøleskap æøå", "Smør – 5 stk"])
any_text = st.one_of(text, norw)
opt_text = st.one_of(st.none(), any_text)
price = st.one_of(
    st.none(), st.floats(min_value=0, max_value=1e9, allow_nan=False, allow_infinity=False)
)

options = st.builds(
    Option,
    name=any_text,
    is_original=st.booleans(),
    price=price,
    currency=st.sampled_from(["NOK", "EUR", "USD", "SEK"]),
    store_name=any_text,
    store_link=any_text,
    price_checked_at=opt_text,
    stock_status=opt_text,
    delivery_info=opt_text,
    pros=st.lists(any_text, max_size=3),
    cons=st.lists(any_text, max_size=3),
    why_consider=opt_text,
    better_value=st.one_of(st.none(), st.booleans()),
    price_confirmed=st.one_of(st.none(), st.booleans()),
)

results = st.builds(
    ResearchResult,
    options=st.lists(options, min_size=1, max_size=4),
    shortfall_note=opt_text,
    recommended_index=st.integers(min_value=0, max_value=3),
    recommendation=any_text,
)

created = st.builds(
    lambda y, mo, d, h, mi: f"{y:04d}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}",
    st.integers(2000, 2099),
    st.integers(1, 12),
    st.integers(1, 28),
    st.integers(0, 23),
    st.integers(0, 59),
)


def reports(item_id):
    return st.builds(
        SavedReport,
        item_id=st.just(item_id),
        created_at=created,
        language=st.sampled_from(["en", "no"]),
        cut_short=st.booleans(),
        result=results,
    )


# Feature: shopping-dashboard-ui, Property 4: Saved reports round trip
@settings(max_examples=100, deadline=None)
@given(first=reports("a"), second=reports("a"), other=reports("b"))
def test_saved_reports_round_trip(first, second, other):
    """**Validates: Requirements 2.2, 2.5, 9.5**"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "reports.json"
        ReportStore(path).save(other)
        ReportStore(path).save(first)

        assert ReportStore(path).get("a") == first
        assert ReportStore(path).get("b") == other

        ReportStore(path).save(second)
        fresh = ReportStore(path)
        assert fresh.get("a") == second
        assert fresh.get("b") == other
        assert set(fresh.all()) == {"a", "b"}
