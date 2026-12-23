"""Tests for the Vivi name in the terminal texts and the dashboard welcome text."""

import importlib

import pytest

from shopping_agent import texts, ui_texts
from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report import render_report
from shopping_agent.wishlist_store import WishlistStore

main = importlib.import_module("shopping_agent.main")


def _option(name, original=False):
    return Option(
        name=name, is_original=original, price=100, store_name="Store",
        store_link="https://example.com/x", price_checked_at=None,
        stock_status=None, delivery_info=None, pros=["a"], cons=["b"],
        why_consider=None if original else "Why",
        better_value=None if original else True,
    )


def _report_inputs():
    item = WishlistItem(id="1", name="TV", link="https://example.com", budget=5000,
                        created_at="2024-01-01T00:00:00")
    result = ResearchResult(
        options=[_option("Orig", True), _option("A"), _option("B"), _option("C")],
        shortfall_note=None, recommended_index=1, recommendation="A is best.",
    )
    return result, item


@pytest.mark.parametrize("table", [texts.EN, texts.NO])
def test_terminal_texts_say_vivi(table):
    assert "Vivi" in table["WELCOME"].splitlines()[0]
    assert "Vivi" in table["REPORT_TITLE"]


def test_welcome_first_lines():
    assert texts.EN["WELCOME"].splitlines()[0] == "Welcome to Vivi, your shopping assistant!"
    assert texts.NO["WELCOME"].splitlines()[0] == "Velkommen til Vivi, din shoppingassistent!"


def test_terminal_chat_prints_new_welcome(tmp_path):
    store = WishlistStore(tmp_path / "wishlist.json")
    out: list[str] = []
    main.run_chat(store, settings=None, agent_factory=lambda: object(),
                  input_fn=lambda _p="": "quit", output_fn=out.append)
    assert out[0].startswith("Welcome to Vivi, your shopping assistant!")


@pytest.mark.parametrize("lang,title", [
    ("en", "Vivi research report"),
    ("no", "Vivi undersøkelsesrapport"),
])
def test_report_title_line(lang, title):
    texts.set_language(lang)
    result, item = _report_inputs()
    assert render_report(result, item).splitlines()[0].startswith(title + ":")


def test_ui_welcome_title_says_vivi():
    assert ui_texts.EN_UI["welcome_title"] == "Welcome to Vivi!"
    assert ui_texts.NO_UI["welcome_title"] == "Velkommen til Vivi!"
    for lang in ("en", "no"):
        assert "Vivi" in ui_texts.get_ui_texts(lang)["welcome_title"]


@pytest.mark.parametrize("table", [texts.EN, texts.NO, ui_texts.EN_UI, ui_texts.NO_UI])
def test_old_app_name_is_gone(table):
    for key, value in table.items():
        assert "personal shopping assistant" not in value.lower(), key
        assert "Shopping assistant" not in value, key
