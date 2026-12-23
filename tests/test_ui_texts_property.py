"""Property test: UI texts exist in both languages with the same placeholders."""

from string import Formatter

from hypothesis import given, settings, strategies as st

from shopping_agent.ui_texts import EN_UI, NO_UI, get_ui_texts

ALL_KEYS = sorted(set(EN_UI) | set(NO_UI))


def _placeholders(value: str) -> set:
    return {name for _, name, _, _ in Formatter().parse(value) if name is not None}


# Feature: shopping-dashboard-ui, Property 12: UI texts exist in both languages
# **Validates: Requirements 4.2**
@settings(max_examples=200)
@given(key=st.sampled_from(ALL_KEYS))
def test_ui_texts_exist_in_both_languages(key):
    assert set(EN_UI) == set(NO_UI)
    assert key in EN_UI and key in NO_UI
    assert _placeholders(NO_UI[key]) == _placeholders(EN_UI[key])
    assert _placeholders(EN_UI[key]) == _placeholders(NO_UI[key])
    for table in (EN_UI, NO_UI):
        assert isinstance(table[key], str) and table[key].strip()
    assert key in get_ui_texts("en")
    assert key in get_ui_texts("no")
