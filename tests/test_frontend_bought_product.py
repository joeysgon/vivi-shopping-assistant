"""File checks (no browser) for task 5.2: the bought product in the other screens."""

import re

import pytest

from shopping_agent.ui_texts import get_ui_texts
from tests.frontend_helpers import VIEWS, static_text_keys

FORBIDDEN = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function")
FILES = ("wishlist.js", "purchases.js", "assistant.js", "home.js")


def read(name: str) -> str:
    return (VIEWS / name).read_text(encoding="utf-8")


def test_wishlist_shows_bought_line_from_purchase_fields():
    source = read("wishlist.js")
    assert 't("item_bought_line"' in source
    for field in ("purchase.product_name", "purchase.store_name", "purchase.price_display"):
        assert field in source
    assert "item.purchase" in source  # nothing extra when there is no purchase


def test_purchases_open_store_only_for_product_link():
    source = read("purchases.js")
    assert "externalLink(record.product_link" in source
    assert 't("btn_open_purchase_store")' in source
    assert "safeUrl(record.product_link)" in source
    assert "_blank" not in source  # externalLink in dom.js sets target and rel
    assert "record.product_name" in source


def test_assistant_prefills_about_and_never_sends_on_load():
    source = read("assistant.js")
    assert 'query.get("about")' in source
    assert "input.value =" in source
    assert "aboutApplied" in source
    # The chat call exists only inside sendQuestion.
    assert source.count('"/api/chat"') == 1
    start = source.index("async function sendQuestion")
    end = source.index("async function startResearch")
    assert start < source.index('"/api/chat"') < end
    # The about block itself does not call the send functions.
    block = source[source.index('query.get("about")'):source.index("// Cleanup")]
    assert "sendQuestion" not in block and "submit(" not in block


def test_home_purchased_section_shows_product_name():
    assert "record.product_name" in read("home.js")


@pytest.mark.parametrize("name", FILES)
def test_no_forbidden_dom_apis(name):
    source = read(name)
    for word in FORBIDDEN:
        assert word not in source, f"{name} uses {word}"


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("lang", ["en", "no"])
def test_literal_text_keys_exist(name, lang):
    texts = get_ui_texts(lang)
    missing = [k for k in static_text_keys(read(name)) if k not in texts]
    assert not missing, f"{name} ({lang}) missing keys: {missing}"
