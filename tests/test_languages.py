"""Example tests for the language feature (en/no). No Bedrock, no network."""

import importlib
import json

from shopping_agent import preferences, texts
from shopping_agent.config import Settings
from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report import render_report, says_nothing_fits
from shopping_agent.research import build_prompt
from shopping_agent.wishlist_store import WishlistStore

main = importlib.import_module("shopping_agent.main")


def run(tmp_path, lines, prefs=None):
    """Run the chat with scripted input. Returns (output list, store)."""
    store = WishlistStore(tmp_path / "wishlist.json")
    feed = iter(lines)
    out: list[str] = []
    main.run_chat(
        store,
        input_fn=lambda _prompt="": next(feed),
        output_fn=out.append,
        preferences_file=prefs,
    )
    return out, store


def run_main(monkeypatch, tmp_path, lines):
    """Run main() with scripted input and a wishlist inside tmp_path."""
    settings_env = Settings(
        aws_region="eu-central-1", model_id="x",
        wishlist_path=tmp_path / "wishlist.json",
        language=__import__("os").environ.get("LANGUAGE", "en"),
    )
    monkeypatch.setattr(main, "load_settings", lambda: settings_env)
    feed = iter(lines)
    out: list[str] = []
    real_run_chat = main.run_chat

    def fake_run_chat(store, settings=None, **kwargs):
        return real_run_chat(
            store, settings, input_fn=lambda _p="": next(feed),
            output_fn=out.append, **kwargs,
        )

    monkeypatch.setattr(main, "run_chat", fake_run_chat)
    main.main()
    return out


def test_language_no_switches_and_saves(tmp_path):
    prefs = tmp_path / "preferences.json"
    out, _ = run(tmp_path, ["language no", "help", "quit"], prefs=prefs)
    assert texts.NO["LANGUAGE_CHANGED"] in out
    assert texts.NO["HELP"] in out
    assert preferences.load_language(prefs) == "no"
    assert "no" in prefs.read_text(encoding="utf-8")


def test_saved_choice_used_on_next_start(monkeypatch, tmp_path):
    (tmp_path / "preferences.json").write_text(
        json.dumps({"version": 1, "language": "no"}), encoding="utf-8")
    monkeypatch.setenv("LANGUAGE", "en")
    out = run_main(monkeypatch, tmp_path, ["help", "quit"])
    assert texts.NO["WELCOME"] in out
    assert texts.NO["HELP"] in out


def test_env_language_used_without_preferences(monkeypatch, tmp_path):
    monkeypatch.setenv("LANGUAGE", "no")
    out = run_main(monkeypatch, tmp_path, ["help", "quit"])
    assert texts.NO["HELP"] in out


def test_broken_preferences_ignored(monkeypatch, tmp_path):
    (tmp_path / "preferences.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("LANGUAGE", "en")
    out = run_main(monkeypatch, tmp_path, ["help", "quit"])
    assert texts.EN["HELP"] in out


def test_unsupported_language_keeps_current(tmp_path):
    prefs = tmp_path / "preferences.json"
    out, _ = run(tmp_path, ["language xx", "help", "quit"], prefs=prefs)
    message = texts.EN["LANGUAGE_UNSUPPORTED"].format(languages="en, no")
    assert message in out
    assert texts.EN["HELP"] in out
    assert not prefs.exists()


def test_language_without_argument_prints_usage(tmp_path):
    out, _ = run(tmp_path, ["language", "quit"])
    assert texts.EN["LANGUAGE_USAGE"] in out


def test_norwegian_priority_and_timeline_stored_in_english(tmp_path):
    lines = ["language no", "add", "Sony TV", "https://example.com/tv", "5000",
             "55 tommer", "Høy", "ingen hast", "list", "quit"]
    out, store = run(tmp_path, lines)
    item = store.load()[0]
    assert item.priority == "High"
    assert item.timeline == "no rush"
    listing = [o for o in out if "Sony TV |" in o][0]
    assert "Høy" in listing
    assert "ingen hast" in listing


def test_build_prompt_has_language_instruction():
    item = WishlistItem(id="1", name="TV", link="https://example.com", budget=5000,
                        created_at="2024-01-01T00:00:00")
    texts.set_language("no")
    assert texts.NO["LANGUAGE_INSTRUCTION"] in build_prompt(item)
    texts.set_language("en")
    prompt = build_prompt(item)
    assert texts.EN["LANGUAGE_INSTRUCTION"] in prompt
    assert texts.NO["LANGUAGE_INSTRUCTION"] not in prompt


def _option(name, price, original=False):
    return Option(
        name=name, is_original=original, price=price, store_name="Store",
        store_link="https://example.com/x", price_checked_at=None,
        stock_status=None, delivery_info=None, pros=["a"], cons=["b"],
        why_consider=None if original else "Billigere",
        better_value=None if original else True,
    )


def test_norwegian_report_words_and_nothing_fits():
    item = WishlistItem(id="1", name="TV", link="https://example.com", budget=5000,
                        created_at="2024-01-01T00:00:00")
    result = ResearchResult(
        options=[_option("Orig", 6000, True), _option("Alt", 4000),
                 _option("Ukjent", None)],
        shortfall_note="Få alternativer.", recommended_index=1,
        recommendation="Alt er best.",
    )
    texts.set_language("no")
    report = render_report(result, item)
    fits = [line.strip() for line in report.splitlines()
            if line.strip().startswith("Passer budsjettet:")]
    assert fits == ["Passer budsjettet: nei", "Passer budsjettet: ja",
                    "Passer budsjettet: ukjent"]
    assert says_nothing_fits("Ingenting passer budsjettet")
