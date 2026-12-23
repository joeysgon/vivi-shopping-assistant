"""Property test for input validation.

Validates: Requirements 1.4, 1.5, 1.6, 1.11
"""

import pytest
from hypothesis import given, settings, strategies as st

from shopping_agent import texts
from shopping_agent.validation import (
    PRIORITIES,
    TIMELINES,
    validate_budget,
    validate_link,
    validate_name,
    validate_priority,
    validate_timeline,
)

# Feature: shopping-assistant-mvp, Property 3: Input validation accepts only valid values

SETTINGS = settings(max_examples=200, deadline=None)

host = st.from_regex(r"[a-z][a-z0-9]{0,10}(\.[a-z]{2,5}){1,2}", fullmatch=True)
path = st.from_regex(r"(/[a-zA-Z0-9_-]{0,8}){0,3}", fullmatch=True)
spaces = st.text(alphabet=" \t\n", max_size=3)


def raises(fn, value):
    with pytest.raises(ValueError):
        fn(value)


# ---- validate_link ----
valid_links = st.builds(
    lambda s, h, p: f"{s}://{h}{p}",
    st.sampled_from(["http", "https", "HTTP", "Https"]),
    host,
    path,
)
invalid_links = st.one_of(
    st.text(max_size=30).filter(lambda t: "://" not in t),
    st.builds(
        lambda s, h: f"{s}://{h}",
        st.sampled_from(["ftp", "file", "javascript", "mailto"]),
        host,
    ),
    st.sampled_from(["http://", "https://", "http:///path", "https://:80", ""]),
    st.builds(lambda h, w: f"https://{h}/a{w}b", host, st.sampled_from([" ", "\t", "\n"])),
)


@SETTINGS
@given(valid_links, spaces, spaces)
def test_link_accepts_valid(link, pre, post):
    assert validate_link(pre + link + post) == link


@SETTINGS
@given(invalid_links)
def test_link_rejects_invalid(text):
    raises(validate_link, text)


# ---- validate_budget ----
valid_budgets = st.one_of(
    st.integers(min_value=1, max_value=10**9).map(str),
    st.builds(
        lambda a, b, sep: f"{a}{sep}{b}",
        st.integers(min_value=0, max_value=10**6),
        st.integers(min_value=0, max_value=99).map(lambda n: f"{n:02d}"),
        st.sampled_from([".", ","]),
    ).filter(lambda t: float(t.replace(",", ".")) > 0),
)
invalid_budgets = st.one_of(
    st.sampled_from(["0", "0.0", "0,00", "-0", "nan", "inf", "-inf", "", "  ", "abc"]),
    st.integers(min_value=1, max_value=10**9).map(lambda n: f"-{n}"),
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz$!?", min_size=1, max_size=10).filter(
        lambda t: t.strip().lower() not in ("nan", "inf", "infinity", "e")
    ),
)


@SETTINGS
@given(valid_budgets)
def test_budget_accepts_positive_numbers(text):
    value = validate_budget(text)
    assert value > 0
    assert value == float(text.replace(",", "."))


@SETTINGS
@given(invalid_budgets)
def test_budget_rejects_invalid(text):
    raises(validate_budget, text)


# ---- validate_name ----
@SETTINGS
@given(st.text(min_size=1, max_size=30).filter(lambda t: t.strip() != ""))
def test_name_accepts_text_with_non_space_char(text):
    assert validate_name(text) == text.strip()


@SETTINGS
@given(st.text(alphabet=" \t\n\r", max_size=10))
def test_name_rejects_blank(text):
    raises(validate_name, text)


# ---- validate_priority / validate_timeline ----
def _case_variants(choices):
    return st.sampled_from(choices).flatmap(
        lambda c: st.tuples(
            st.just(c),
            st.lists(st.booleans(), min_size=len(c), max_size=len(c)).map(
                lambda flags: "".join(
                    ch.upper() if f else ch.lower() for ch, f in zip(c, flags)
                )
            ),
        )
    )


@SETTINGS
@given(_case_variants(PRIORITIES), spaces, spaces)
def test_priority_accepts_allowed(pair, pre, post):
    official, typed = pair
    assert validate_priority(pre + typed + post) == official


@SETTINGS
@given(_case_variants(TIMELINES), spaces, spaces)
def test_timeline_accepts_allowed(pair, pre, post):
    official, typed = pair
    assert validate_timeline(pre + typed + post) == official


def _not_allowed(choices, words):
    allowed = {c.lower() for c in choices} | {w.lower() for w in words.values()}
    return st.text(max_size=20).filter(lambda t: " ".join(t.split()).lower() not in allowed)


@SETTINGS
@given(_not_allowed(PRIORITIES, texts.PRIORITY_WORDS["no"]))
def test_priority_rejects_others(text):
    raises(validate_priority, text)


@SETTINGS
@given(_not_allowed(TIMELINES, texts.TIMELINE_WORDS["no"]))
def test_timeline_rejects_others(text):
    raises(validate_timeline, text)
