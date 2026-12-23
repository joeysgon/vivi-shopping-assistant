"""Property test for purchase validation."""

import math
import re
from datetime import date, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.purchase_store import PurchaseValidationError, validate_purchase

TODAY = date(2025, 6, 15)

store_names = st.one_of(
    st.text(max_size=20),
    st.text(alphabet=" \t\n\u00a0", max_size=6),
    st.just(""),
    st.just("   "),
    st.sampled_from(["Elkjøp", "  Power  ", "Komplett"]),
)

_PRICE_TEXT = re.compile(r"[+]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")

price_inputs = st.one_of(
    st.floats(allow_nan=True, allow_infinity=True),
    st.integers(min_value=-10_000, max_value=10_000_000),
    st.sampled_from(
        ["1 299,50", "1\u00a0299,50", "abc", "", "-5", "0", "nan", "inf", "-inf", "12.5", " 7 "]
    ),
    st.text(alphabet="0123456789 ,.-+eE\u00a0nainf", max_size=10),
    st.decimals(min_value=0, max_value=100000, places=2, allow_nan=False).map(str),
)

_day = st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31))
date_inputs = st.one_of(
    _day.map(lambda d: d.isoformat()),
    st.integers(min_value=-3, max_value=3).map(lambda n: (TODAY + timedelta(days=n)).isoformat()),
    st.sampled_from(["2025-02-30", "2025-13-01", "", "not a date", "2025-6-15", "15/06/2025"]),
    st.text(alphabet="0123456789-: abc", max_size=12),
)


def _ref_price_ok(price) -> bool:
    if isinstance(price, bool):
        return False
    if isinstance(price, (int, float)):
        return math.isfinite(price) and price > 0
    text = re.sub(r"\s+", "", price).replace(",", ".")
    if not _PRICE_TEXT.fullmatch(text):
        return False
    value = float(text)
    return math.isfinite(value) and value > 0


def _ref_date_ok(text: str) -> bool:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text.strip())
    if not m:
        return False
    try:
        d = date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return False
    return d <= TODAY


def _ref_first_failure(store, price, day) -> str | None:
    if not store.strip():
        return "store_name"
    if not _ref_price_ok(price):
        return "price"
    if not _ref_date_ok(day):
        return "purchased_on"
    return None


# Feature: shopping-dashboard-ui, Property 6: Purchase input is validated
# **Validates: Requirements 8.4, 9.4, 9.7, 15.3**
@settings(max_examples=300, deadline=None)
@given(store=store_names, price=price_inputs, day=date_inputs)
def test_purchase_input_is_validated(store, price, day):
    expected_field = _ref_first_failure(store, price, day)
    if expected_field is None:
        clean_store, value, clean_day = validate_purchase(store, price, day, today=TODAY)
        assert clean_store == store.strip()
        assert math.isfinite(value) and value > 0
        assert date.fromisoformat(clean_day) <= TODAY
    else:
        try:
            validate_purchase(store, price, day, today=TODAY)
        except PurchaseValidationError as exc:
            assert isinstance(exc, ValueError)
            assert exc.field == expected_field
        else:
            raise AssertionError(f"accepted invalid input: {store!r}, {price!r}, {day!r}")
