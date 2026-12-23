"""Keys that the views build in code ("WORD_" + fit, "verdict_" + name ...) must exist in both languages."""

import re

import pytest

from shopping_agent import texts, ui_texts
from shopping_agent.verdict import ICONS
from tests.frontend_helpers import STATIC, VIEWS

VERDICTS = ["good_moment", "at_budget", "close", "wait", "not_researched"]

# prefix used in the JS  ->  every value the code can put after it
DYNAMIC = {
    "WORD_": ["YES", "NO", "UNKNOWN"],
    "verdict_": VERDICTS,
    "verdict_icon_": VERDICTS,
    "reason_": ["good_moment", "at_budget", "close", "wait", "no_price", "not_researched"],
    "priority_": list(texts.PRIORITIES),
    "timeline_": list(texts.TIMELINES),
    "chat_suggestions_item_": ["1", "2", "3"],
    "chat_suggestions_all_": ["1", "2", "3"],
}


def _js_sources() -> str:
    return "\n".join(p.read_text("utf-8") for p in [*STATIC.glob("*.js"), *VIEWS.glob("*.js")])


@pytest.mark.parametrize("lang", ["en", "no"])
@pytest.mark.parametrize("prefix", sorted(DYNAMIC))
def test_every_dynamic_suffix_exists(prefix, lang):
    known = ui_texts.get_ui_texts(lang)
    missing = [prefix + s for s in DYNAMIC[prefix] if prefix + s not in known]
    assert not missing, f"{lang}: {missing}"


def test_dynamic_prefixes_in_code_are_all_covered():
    # Any t("prefix_" + x) or t(prefix + n) found in the JS must be in DYNAMIC.
    found = set(re.findall(r"""\bt\(\s*["']([A-Za-z0-9_]+_)["']\s*\+""", _js_sources()))
    assert found, "expected dynamic keys in the code"
    assert found <= set(DYNAMIC), found - set(DYNAMIC)


def test_verdict_icons_match_texts():
    for lang in ("en", "no"):
        known = ui_texts.get_ui_texts(lang)
        for verdict, icon in ICONS.items():
            assert known[f"verdict_icon_{verdict}"] == icon


def test_reason_keys_used_by_verdict_py_exist():
    source = (STATIC.parents[1] / "verdict.py").read_text("utf-8")
    keys = set(re.findall(r'"(reason_[a-z_]+)"', source))
    assert keys
    for lang in ("en", "no"):
        known = ui_texts.get_ui_texts(lang)
        assert keys <= set(known), keys - set(known)


def test_same_placeholders_in_both_languages_for_dynamic_keys():
    en, no = ui_texts.get_ui_texts("en"), ui_texts.get_ui_texts("no")
    for prefix, suffixes in DYNAMIC.items():
        for s in suffixes:
            key = prefix + s
            assert set(re.findall(r"\{(\w+)\}", en[key])) == set(re.findall(r"\{(\w+)\}", no[key])), key
