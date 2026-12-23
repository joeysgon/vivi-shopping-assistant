# Feature: shopping-assistant-mvp, Property 11: Øre prices are confirmed
"""Property test for prices with øre. **Validates: Requirements 4.4, 6.2, 6.3**"""

import re

from hypothesis import assume, given, settings, strategies as st

from shopping_agent.verify import price_on_page

SEPARATORS = ["", " ", "\u00a0", "\u202f", "."]

kroner_st = st.integers(min_value=1, max_value=1_000_000)
ore_st = st.integers(min_value=1, max_value=99)
sep_st = st.sampled_from(SEPARATORS)
non_digit_text = st.text(alphabet=st.characters(blacklist_categories=("Nd", "Cs")), max_size=30).filter(
    lambda t: not re.search(r"\d", t) and not any(c.isdigit() for c in t)
)


def _group(n: int, sep: str) -> str:
    digits = str(n)
    if not sep or n < 1000:
        return digits
    groups = []
    while digits:
        groups.insert(0, digits[-3:])
        digits = digits[:-3]
    return sep.join(groups)


def _price(kroner: int, ore: int) -> float:
    return round(kroner + ore / 100, 2)


@settings(max_examples=200)
@given(kroner=kroner_st, ore=ore_st, sep=sep_st, dec=st.sampled_from([",", "."]), before=non_digit_text, after=non_digit_text)
def test_exact_ore_form_confirms(kroner, ore, sep, dec, before, after):
    text = f"{before}{_group(kroner, sep)}{dec}{ore:02d}{after}"
    assert price_on_page(_price(kroner, ore), text)


@settings(max_examples=200)
@given(
    kroner=kroner_st,
    ore=ore_st,
    sep=sep_st,
    rounded_up=st.booleans(),
    suffix=st.sampled_from(["", ",-", ",00", " kr", "kr"]),
    before=non_digit_text,
    after=non_digit_text,
)
def test_rounded_whole_krone_forms_confirm(kroner, ore, sep, rounded_up, suffix, before, after):
    whole = kroner + 1 if rounded_up else kroner
    text = f"{before}{_group(whole, sep)}{suffix}{after}"
    assert price_on_page(_price(kroner, ore), text)


@settings(max_examples=200)
@given(
    kroner=kroner_st,
    ore=ore_st,
    other=st.integers(min_value=0, max_value=1_000_010),
    before=non_digit_text,
    after=non_digit_text,
)
def test_number_two_kroner_away_does_not_confirm(kroner, ore, other, before, after):
    # At least 2 kroner from both the rounded-down and rounded-up values.
    assume(other <= kroner - 2 or other >= kroner + 3)
    assert not price_on_page(_price(kroner, ore), f"{before}{other}{after}")
