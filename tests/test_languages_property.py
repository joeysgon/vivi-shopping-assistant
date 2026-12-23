"""Property test: both languages have every text, and Norwegian choice words work."""

import string

import pytest
from hypothesis import given, settings, strategies as st

from shopping_agent import texts, validation


@pytest.fixture(autouse=True)
def reset_language():
    """Always go back to English after each test."""
    texts.set_language("en")
    yield
    texts.set_language("en")


def _placeholders(template: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(template) if f is not None}


# Feature: shopping-assistant-mvp, Property 10: Both languages have every text
def test_same_keys_in_both_languages():
    assert set(texts.EN) == set(texts.NO)


# Feature: shopping-assistant-mvp, Property 10: Both languages have every text
@settings(max_examples=100)
@given(key=st.sampled_from(sorted(set(texts.EN) | set(texts.NO))))
def test_same_placeholders_for_every_key(key):
    assert key in texts.EN and key in texts.NO
    assert _placeholders(texts.EN[key]) == _placeholders(texts.NO[key])


def _mangle(word: str, mode: str, left: str, right: str) -> str:
    cased = {"same": word, "lower": word.lower(), "upper": word.upper(),
             "swap": word.swapcase()}[mode]
    return left + cased + right


_modes = st.sampled_from(["same", "lower", "upper", "swap"])
_space = st.text(alphabet=" \t", max_size=3)


# Feature: shopping-assistant-mvp, Property 10: Both languages have every text
@settings(max_examples=100)
@given(value=st.sampled_from(texts.PRIORITIES), mode=_modes, left=_space, right=_space)
def test_norwegian_priority_accepted(value, mode, left, right):
    typed = _mangle(texts.PRIORITY_WORDS["no"][value], mode, left, right)
    assert validation.validate_priority(typed) == value


# Feature: shopping-assistant-mvp, Property 10: Both languages have every text
@settings(max_examples=100)
@given(value=st.sampled_from(texts.TIMELINES), mode=_modes, left=_space, right=_space)
def test_norwegian_timeline_accepted(value, mode, left, right):
    typed = _mangle(texts.TIMELINE_WORDS["no"][value], mode, left, right)
    assert validation.validate_timeline(typed) == value
