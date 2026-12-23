"""Property test for render_report (every required field is shown)."""

import string

from hypothesis import given, settings, strategies as st

from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report import budget_fit, format_price, render_report

# Simple one-line text: no line breaks, no leading or trailing spaces.
simple = st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=12)
phrase = st.lists(simple, min_size=1, max_size=3).map(" ".join)
prices = st.one_of(st.none(), st.integers(0, 100000).map(lambda n: n / 4))
maybe = st.one_of(st.none(), phrase)
currencies = st.sampled_from(["NOK", "EUR"])


@st.composite
def options(draw, is_original: bool, currency: str):
    return Option(
        name=draw(phrase),
        is_original=is_original,
        price=draw(prices),
        currency=currency,
        store_name=draw(phrase),
        store_link="https://" + draw(simple) + ".example/" + draw(simple),
        price_checked_at=draw(st.one_of(st.none(), st.just("2025-01-02T10:30:00"))),
        stock_status=draw(maybe),
        delivery_info=draw(maybe),
        pros=draw(st.lists(phrase, max_size=4)),
        cons=draw(st.lists(phrase, max_size=4)),
        why_consider=None if is_original else draw(phrase),
        better_value=None if is_original else draw(st.booleans()),
    )


@st.composite
def cases(draw):
    currency = draw(currencies)
    alt_count = draw(st.integers(0, 5))
    opts = [draw(options(True, currency))]
    opts += [draw(options(False, currency)) for _ in range(alt_count)]
    result = ResearchResult(
        options=opts,
        shortfall_note=draw(st.one_of(st.none(), phrase)),
        recommended_index=draw(st.integers(0, len(opts) - 1)),
        recommendation=draw(phrase),
    )
    item = WishlistItem(
        id="id1",
        name=draw(phrase),
        link="https://example.com/x",
        budget=float(draw(st.integers(1, 100000))),
        currency=currency,
        created_at="2025-01-01T00:00:00",
    )
    return result, item


# Feature: shopping-assistant-mvp, Property 6: Rendered report shows every required field
# Validates: Requirements 4.12, 5.1, 5.5, 5.6, 5.7, 5.9, 5.10, 5.11, 6.1
@settings(max_examples=200, deadline=None)
@given(cases())
def test_rendered_report_shows_every_required_field(case):
    result, item = case
    text = render_report(result, item)

    # Header, then one blank-line separated block per option (no blank lines inside).
    blocks = text.split("\n\n")[1 : 1 + len(result.options)]
    assert len(blocks) == len(result.options)

    for option, block in zip(result.options, blocks):
        assert option.name in block
        assert format_price(option.price, option.currency) in block
        if option.price is None:
            assert "unknown" in block
        assert option.store_name in block
        assert option.store_link in block
        for pro in option.pros:
            assert pro in block
        for con in option.cons:
            assert con in block
        assert f"Fits budget: {budget_fit(option.price, item.budget)}" in block
        if option.price_checked_at:
            assert option.price_checked_at in block
        if option.stock_status:
            assert option.stock_status in block
        if option.delivery_info:
            assert option.delivery_info in block
        assert ("[Your product]" in block) == option.is_original
        if not option.is_original:
            assert option.why_consider in block
            expected = "yes" if option.better_value else "no"
            assert f"Better value than your product: {expected}" in block

    last_line = [ln for ln in text.split("\n") if ln.strip()][-1]
    assert result.recommendation in last_line
