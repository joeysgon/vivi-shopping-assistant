"""Example tests for the research budget flow in the chat (Req 16). No Bedrock, no network."""

import time

from shopping_agent import research, texts, tools
from shopping_agent.config import Settings
from shopping_agent.models import ResearchResult
from shopping_agent.research import ResearchError
from shopping_agent.tools import PageLog, ResearchBudget

from .test_chat import ADD_ITEM, good_result, main, run


def make_settings(tmp_path, **overrides):
    return Settings(
        aws_region="eu-central-1", model_id="test-model",
        wishlist_path=tmp_path / "wishlist.json", **overrides,
    )


def run_with(tmp_path, lines, settings=None):
    """Like test_chat.run, but passes settings to the chat."""
    from shopping_agent.wishlist_store import WishlistStore

    store = WishlistStore(tmp_path / "wishlist.json")
    feed = iter(lines)
    out: list[str] = []
    main.run_chat(
        store, settings=settings, agent_factory=lambda: object(),
        input_fn=lambda _prompt="": next(feed), output_fn=out.append,
    )
    return out


def patch_tools(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", lambda query: [])
    monkeypatch.setattr(tools, "_download", lambda url: ("<p>text</p>", url))


def tool_user(searches, reads, replies):
    """A fake research_item that calls the real tools and records their replies."""
    def fake(item, agent):
        tools.research_budget.start()
        for i in range(searches):
            replies.append(tools.search_web(f"query {i}"))
        for i in range(reads):
            replies.append(tools.read_page(f"https://shop{i}.example.com/p"))
        return good_result(), []
    return fake


def test_progress_lines_and_limit_message(tmp_path, monkeypatch):
    patch_tools(monkeypatch)
    replies: list[str] = []
    monkeypatch.setattr(main, "research_item", tool_user(3, 3, replies))
    settings = make_settings(tmp_path, research_max_page_reads=2, research_max_searches=1)
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "quit"], settings)

    assert out.count("  Searching: query 0") == 1
    assert "  Reading: shop0.example.com" in out
    assert "  Reading: shop1.example.com" in out
    assert sum(line.startswith("  Searching:") for line in out) == 1
    assert sum(line.startswith("  Reading:") for line in out) == 2
    assert replies.count(tools.LIMIT_MESSAGE) == 2 + 1  # 2 extra searches, 1 extra read
    assert (tools.research_budget.searches, tools.research_budget.page_reads) == (1, 2)
    assert any(texts.CUT_SHORT_NOTE in line for line in out)


def test_no_cut_short_note_when_within_limits(tmp_path, monkeypatch):
    patch_tools(monkeypatch)
    monkeypatch.setattr(main, "research_item", tool_user(1, 1, []))
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "quit"], make_settings(tmp_path))
    assert not any(texts.CUT_SHORT_NOTE in line for line in out)


def test_timeout_prints_message_and_chat_continues(tmp_path, monkeypatch):
    def slow(item, agent):
        time.sleep(1.5)
        return good_result(), []

    monkeypatch.setattr(main, "research_item", slow)
    # The chat waits max_seconds + margin; with margin 0 that is 0.5 seconds.
    monkeypatch.setattr(main, "TIMEOUT_MARGIN_SECONDS", 0)
    settings = make_settings(tmp_path, research_time_limit_seconds=0.5)
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "list", "quit"], settings)
    assert texts.RESEARCH_TIMEOUT in out
    assert out.index(texts.RESEARCH_TIMEOUT) < len(out) - 2
    assert out[-1] == texts.GOODBYE
    assert any(line.startswith("1. Sony TV") for line in out)  # `list` ran after


def test_success_ends_with_done_line(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "research_item", lambda item, agent: (good_result(), []))
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "quit"], make_settings(tmp_path))
    assert out[-2] == texts.RESEARCH_DONE_IN.format(seconds=0)
    assert out[-2].startswith("Done in ")


def test_research_error_shows_error_and_elapsed_and_continues(tmp_path, monkeypatch):
    def fail(item, agent):
        raise ResearchError("Bedrock said no")

    monkeypatch.setattr(main, "research_item", fail)
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "list", "quit"], make_settings(tmp_path))
    i = out.index("Bedrock said no")
    assert out[i + 1].startswith("Done in ")
    assert any(line.startswith("1. Sony TV") for line in out[i:])


def test_generic_exception_shows_error_and_elapsed_and_continues(tmp_path, monkeypatch):
    def fail(item, agent):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(main, "research_item", fail)
    out = run_with(tmp_path, ADD_ITEM + ["research 1", "list", "quit"], make_settings(tmp_path))
    i = out.index(texts.research_error("kaboom"))
    assert out[i + 1].startswith("Done in ")
    assert any(line.startswith("1. Sony TV") for line in out[i:])


def test_progress_and_done_lines_are_norwegian_after_language_no(tmp_path, monkeypatch):
    patch_tools(monkeypatch)
    monkeypatch.setattr(main, "research_item", tool_user(1, 1, []))
    out = run_with(
        tmp_path, ["language no"] + ADD_ITEM + ["research 1", "quit"], make_settings(tmp_path)
    )
    assert "  Søker: query 0" in out
    assert "  Leser: shop0.example.com" in out
    assert any(line.startswith("Ferdig på ") and line.endswith(" sekunder.") for line in out)
    assert not any(line.startswith(("  Searching:", "  Reading:", "Done in")) for line in out)


def test_retry_does_not_restart_the_budget(monkeypatch):
    class CountingBudget(ResearchBudget):
        starts = 0

        def start(self):
            self.starts += 1
            super().start()

    calls = []
    bad = ResearchResult(
        options=[], shortfall_note=None, recommended_index=0, recommendation="",
    )

    def fake_run_structured(agent, prompt):
        calls.append(prompt)
        return bad if len(calls) == 1 else good_result()

    monkeypatch.setattr(research, "run_structured", fake_run_structured)
    from shopping_agent.models import WishlistItem

    item = WishlistItem(
        id="1", name="Sony TV", link="https://example.com/tv", budget=5000,
        requirements="", priority="Medium", timeline="no rush",
        created_at="2024-01-01T00:00:00",
    )
    budget = CountingBudget(started_at=123.0)
    research.research_item(item, agent=object(), log=PageLog(), budget=budget)

    assert len(calls) == 2  # the bad first answer caused a retry
    assert "previous answer had these problems" in calls[1]
    assert budget.starts == 1
