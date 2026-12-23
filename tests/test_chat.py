"""Example tests for the terminal chat (main.run_chat). No Bedrock, no network."""

import importlib

from shopping_agent import texts
from shopping_agent.models import Option, ResearchResult
from shopping_agent.research import ResearchError
from shopping_agent.wishlist_store import WishlistStore

# The package exports a function named `main`, so import the module explicitly.
main = importlib.import_module("shopping_agent.main")


def run(tmp_path, lines, agent_factory=None):
    """Run the chat with scripted input. Returns (output list, store)."""
    store = WishlistStore(tmp_path / "wishlist.json")
    feed = iter(lines)
    out: list[str] = []
    main.run_chat(
        store,
        settings=None,
        agent_factory=agent_factory or (lambda: object()),
        input_fn=lambda _prompt="": next(feed),
        output_fn=out.append,
    )
    return out, store


ADD_ITEM = ["add", "Sony TV", "https://example.com/tv", "5000", "55 inch", "", ""]


def make_option(name, price, original=False):
    return Option(
        name=name, is_original=original, price=price, store_name="Store",
        store_link="https://example.com/" + name.replace(" ", "-"),
        price_checked_at="2024-01-01T00:00:00", stock_status="in stock",
        delivery_info=None, pros=["good"], cons=["bad"],
        why_consider=None if original else "Cheaper",
        better_value=None if original else True,
    )


def good_result():
    return ResearchResult(
        options=[
            make_option("Original", 4500, True),
            make_option("Alt 1", 4000),
            make_option("Alt 2", 4200),
            make_option("Alt 3", 4800),
        ],
        shortfall_note=None,
        recommended_index=1,
        recommendation="Alt 1 is the best choice.",
    )


def test_welcome_lists_commands(tmp_path):
    out, _ = run(tmp_path, ["quit"])
    assert out[0] == texts.WELCOME
    for command in ("add", "list", "research", "help", "quit"):
        assert command in out[0]


def test_add_flow_stores_typed_values_and_defaults(tmp_path):
    out, store = run(tmp_path, ADD_ITEM + ["quit"])
    (item,) = store.load()
    assert item.name == "Sony TV"
    assert item.link == "https://example.com/tv"
    assert item.budget == 5000
    assert item.requirements == "55 inch"
    assert item.priority == "Medium"
    assert item.timeline == "no rush"
    assert texts.item_added("Sony TV", 1) in out


def test_add_flow_stores_explicit_priority_and_timeline(tmp_path):
    lines = ["add", "Cam", "http://x.com", "100", "", "High", "ASAP", "quit"]
    _, store = run(tmp_path, lines)
    (item,) = store.load()
    assert (item.priority, item.timeline) == ("High", "ASAP")


def test_invalid_inputs_are_reasked_with_friendly_messages(tmp_path):
    lines = ["add", "  ", "Sony TV", "not a link", "https://example.com/tv",
             "abc", "-5", "5000", "", "", "", "quit"]
    out, store = run(tmp_path, lines)
    assert out.count(texts.ERR_NAME) == 1
    assert out.count(texts.ERR_LINK) == 1
    assert out.count(texts.ERR_BUDGET) == 2
    (item,) = store.load()
    assert item.name == "Sony TV" and item.budget == 5000


def test_list_shows_item_and_empty_message(tmp_path):
    out, _ = run(tmp_path, ["list"] + ADD_ITEM + ["list", "quit"])
    assert texts.EMPTY_WISHLIST in out
    listing = out[out.index(texts.item_added("Sony TV", 1)) + 1]
    assert listing.startswith("1. Sony TV")
    assert "5000" in listing


def test_quit_ends_chat(tmp_path):
    out, _ = run(tmp_path, ["quit"])
    assert out[-1] == texts.GOODBYE


def test_unknown_command_prints_help_and_continues(tmp_path):
    out, _ = run(tmp_path, ["dance", "list", "quit"])
    assert texts.UNKNOWN_COMMAND in out
    assert texts.EMPTY_WISHLIST in out  # the chat kept going


def test_research_prints_report(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "research_item", lambda item, agent: (good_result(), []))
    out, _ = run(tmp_path, ADD_ITEM + ["research 1", "quit"])
    assert texts.RESEARCHING in out
    assert "Alt 1" in "\n".join(out)


def test_research_prints_validation_problems(tmp_path, monkeypatch):
    monkeypatch.setattr(
        main, "research_item", lambda item, agent: (good_result(), ["bad price"])
    )
    out, _ = run(tmp_path, ADD_ITEM + ["research 1", "quit"])
    assert texts.VALIDATION_WARNING in out
    assert "  - bad price" in out


def test_research_error_from_research_item_continues(tmp_path, monkeypatch):
    def fail(item, agent):
        raise ResearchError("Bedrock is unavailable")

    monkeypatch.setattr(main, "research_item", fail)
    out, _ = run(tmp_path, ADD_ITEM + ["research 1", "list", "quit"])
    assert "Bedrock is unavailable" in out
    assert any(line.startswith("1. Sony TV") for line in out)
    assert out[-1] == texts.GOODBYE


def test_generic_exception_from_research_item_continues(tmp_path, monkeypatch):
    def fail(item, agent):
        raise RuntimeError("boom")

    monkeypatch.setattr(main, "research_item", fail)
    out, _ = run(tmp_path, ADD_ITEM + ["research 1", "list", "quit"])
    assert texts.research_error("boom") in out
    assert any(line.startswith("1. Sony TV") for line in out)


def test_agent_factory_failure_continues(tmp_path):
    def factory():
        raise ResearchError("no credentials")

    out, _ = run(tmp_path, ADD_ITEM + ["research 1", "list", "quit"], factory)
    assert "no credentials" in out
    assert any(line.startswith("1. Sony TV") for line in out)

    def bad_factory():
        raise ValueError("bad setup")

    out, _ = run(tmp_path / "b", ADD_ITEM + ["research 1", "list", "quit"], bad_factory)
    assert texts.research_error("bad setup") in out
    assert out[-1] == texts.GOODBYE


def test_research_without_number_prints_usage(tmp_path):
    out, _ = run(tmp_path, ["research", "research abc", "quit"])
    assert out.count(texts.RESEARCH_USAGE) == 2


def test_research_with_bad_number_prints_message(tmp_path):
    out, _ = run(tmp_path, ADD_ITEM + ["research 5", "research 0", "quit"])
    assert out.count(texts.RESEARCH_BAD_NUMBER) == 2
