# Feature: shopping-assistant-mvp, Property 8: Prices are found in common Norwegian formats
"""Property test for price_on_page. **Validates: Requirements 4.4, 4.7, 6.2, 6.3, 6.4, 6.5**"""

import re

from hypothesis import assume, given, settings, strategies as st

from shopping_agent.verify import price_on_page

SEPARATORS = ["", " ", "\u00a0", "\u202f", "."]
SUFFIXES = ["", ",-", ",00", " kr", "kr"]

prices = st.integers(min_value=1, max_value=1_000_000)
# Random text without digits (and without the kr/comma tricks being needed).
non_digit_text = st.text(alphabet=st.characters(blacklist_categories=("Nd", "Cs")), max_size=30).filter(
    lambda t: not any(c.isdigit() for c in t) and not re.search(r"\d", t)
)


def _group(price: int, sep: str) -> str:
    digits = str(price)
    if not sep:
        return digits
    groups = []
    while digits:
        groups.insert(0, digits[-3:])
        digits = digits[:-3]
    return sep.join(groups)


@st.composite
def formatted_price(draw, price_strategy=prices):
    price = draw(price_strategy)
    sep = draw(st.sampled_from(SEPARATORS))
    style = draw(st.sampled_from(["", ",-", ",00", " kr", "kr prefix"]))
    body = _group(price, sep)
    if style == "kr prefix":
        return price, "kr " + body
    return price, body + style


@settings(max_examples=200)
@given(item=formatted_price(), before=non_digit_text, after=non_digit_text)
def test_formatted_price_is_found(item, before, after):
    price, text = item
    # Keep a boundary so a comma/dash in the random text cannot glue onto the number oddly.
    assert price_on_page(price, f"{before}{text}{after}")


@settings(max_examples=200)
@given(text=non_digit_text)
def test_text_without_digits_is_false(text):
    assert not price_on_page(1000, text)
    assert not price_on_page(7, text)


@settings(max_examples=300)
@given(a=formatted_price(), b=prices, before=non_digit_text, after=non_digit_text)
def test_other_price_not_confirmed(a, b, before, after):
    price_a, text_a = a
    assume(price_a != b)
    # Documented true ambiguity: a number written with digit groups ("1 000 000", "7 670")
    # legitimately contains smaller numbers as its own groups ("1 000", "7", "670").
    # Skip b when its digits equal one group or a run of consecutive groups of a's text.
    tokens = re.findall(r"\d+", text_a)
    runs = {"".join(tokens[i:j]) for i in range(len(tokens)) for j in range(i + 1, len(tokens) + 1)}
    assume(str(b) not in runs)
    assert not price_on_page(b, f"{before}{text_a}{after}")
