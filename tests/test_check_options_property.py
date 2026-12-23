"""Property test for check_options (store link checks against the page log)."""

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.models import Option, ResearchResult
from shopping_agent.tools import PageLog, PageRecord
from shopping_agent.verify import COMPARISON_SITES, check_options


def _spaced(n: int) -> str:
    return f"{n:,}".replace(",", " ")


@st.composite
def _option_specs(draw):
    kind = draw(st.sampled_from(["comparison", "read", "read_via_final", "unread"]))
    return {
        "kind": kind,
        "site": draw(st.sampled_from(COMPARISON_SITES)),
        "www": draw(st.booleans()),
        "path": draw(st.sampled_from(["", "/", "/p/123", "/produkt/abc?x=1"])),
        "price": draw(st.one_of(st.none(), st.integers(min_value=1, max_value=999_999))),
        "on_page": draw(st.booleans()),
        "ai_checked_at": draw(st.one_of(st.none(), st.text(max_size=20))),
        "ai_confirmed": draw(st.sampled_from([None, True, False])),
        "fetched_at": draw(st.sampled_from(["2026-12-20 14:05", "2027-01-02 09:30"])),
    }


# Feature: shopping-assistant-mvp, Property 9: Store links are checked against the page log
# **Validates: Requirements 13.4, 13.6**
@settings(max_examples=200, deadline=None)
@given(st.lists(_option_specs(), min_size=1, max_size=6))
def test_store_links_are_checked_against_page_log(specs):
    log = PageLog()
    options = []
    records = {}
    for i, s in enumerate(specs):
        name = f"Product number {i}"
        if s["kind"] == "comparison":
            link = f"https://{'www.' if s['www'] else ''}{s['site']}{s['path']}"
        else:
            link = f"https://www.store{i}.example/product{i}"
        if s["kind"] in ("read", "read_via_final"):
            if s["price"] is not None and s["on_page"]:
                text = f"Produkt. Pris: {_spaced(s['price'])} kr. På lager."
            else:
                text = "Produkt uten pris. På lager."
            if s["kind"] == "read":
                url, final = link, link
            else:
                url, final = f"https://affiliate{i}.example/go?to={i}", link
            record = PageRecord(url, final, text, s["fetched_at"])
            log.record(record)
            records[i] = record
        options.append(
            Option(
                name=name,
                is_original=(i == 0),
                price=float(s["price"]) if s["price"] is not None else None,
                store_name="Shop",
                store_link=link,
                price_checked_at=s["ai_checked_at"],
                stock_status=None,
                delivery_info=None,
                pros=[],
                cons=[],
                why_consider=None,
                better_value=None,
                price_confirmed=s["ai_confirmed"],
            )
        )
    result = ResearchResult(
        options=options, shortfall_note=None, recommended_index=0, recommendation="x"
    )

    problems = check_options(result, log)

    for i, (s, option) in enumerate(zip(specs, result.options)):
        mentions = [p for p in problems if f"'{option.name}'" in p]
        if s["kind"] in ("comparison", "unread"):
            assert len(mentions) == 1
            assert option.price_checked_at is None
            assert option.price_confirmed is (False if option.price is not None else None)
        else:
            assert mentions == []
            record = records[i]
            assert option.price_checked_at == record.fetched_at
            if option.price is None:
                assert option.price_confirmed is None
            else:
                expected = s["on_page"]
                assert option.price_confirmed is expected
    assert len(problems) == sum(1 for s in specs if s["kind"] in ("comparison", "unread"))
