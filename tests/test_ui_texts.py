"""Tests for the dashboard UI texts: both languages match, merged keys exist."""

import re

import pytest

from shopping_agent import texts
from shopping_agent.ui_texts import EN_UI, NO_UI, get_ui_texts

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_FUTURE_WORDS = ("will drop", "will fall", "vil falle", "vil synke", "will go down")


def test_same_keys():
    assert set(EN_UI) == set(NO_UI)


def test_same_placeholders():
    for key in EN_UI:
        assert set(_PLACEHOLDER.findall(EN_UI[key])) == set(_PLACEHOLDER.findall(NO_UI[key])), key


@pytest.mark.parametrize("lang", ["en", "no"])
def test_merged_keys(lang):
    merged = get_ui_texts(lang)
    for key in ("tab_home", "PRICE_NOTE", "REPORT_TITLE", "WORD_YES", "WORD_NO",
                "WORD_UNKNOWN", "PRICE_NOT_CONFIRMED", "CUT_SHORT_NOTE", "RESEARCH_TIMEOUT"):
        assert key in merged
    for p in texts.PRIORITIES:
        assert f"priority_{p}" in merged
    for t in texts.TIMELINES:
        assert f"timeline_{t}" in merged


def test_merged_uses_requested_language_not_global():
    texts.set_language("en")
    assert get_ui_texts("no")["priority_High"] == "Høy"
    assert get_ui_texts("en")["priority_High"] == "High"


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        get_ui_texts("de")


def test_no_future_price_talk():
    for table in (EN_UI, NO_UI):
        for key, value in table.items():
            assert not any(w in value.lower() for w in _FUTURE_WORDS), key
