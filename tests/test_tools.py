"""Edge-case tests for the tools. No real network is used."""

import pytest

from shopping_agent import tools


def _boom(*_args, **_kwargs):
    raise RuntimeError("network down")


def test_search_web_returns_message_when_search_raises(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", _boom)
    result = tools.search_web("sofa")
    assert isinstance(result, str)
    assert "network down" in result
    assert len(result) < 300


def test_search_web_returns_message_when_no_results(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", lambda query: [])
    result = tools.search_web("sofa")
    assert isinstance(result, str)
    assert "No results" in result
    assert len(result) < 300


def test_read_page_returns_message_when_download_raises(monkeypatch):
    monkeypatch.setattr(tools, "_download", _boom)
    result = tools.read_page("https://example.com/a")
    assert isinstance(result, str)
    assert "Could not read the page" in result


@pytest.mark.parametrize(
    "url",
    ["ftp://example.com/file", "file:///etc/passwd", "javascript:alert(1)", "example.com", "", "http://"],
)
def test_read_page_rejects_non_http_urls(monkeypatch, url):
    monkeypatch.setattr(tools, "_download", _boom)  # must not be reached
    result = tools.read_page(url)
    assert "http://" in result and "https://" in result
    assert "network down" not in result


def test_read_page_records_full_text_and_final_url(monkeypatch):
    long_text = "word " * 3000  # longer than MAX_PAGE_CHARS
    monkeypatch.setattr(
        tools, "_download",
        lambda url: (f"<html><body><p>{long_text}</p></body></html>", "https://shop.no/final"),
    )
    tools.page_log.clear()
    result = tools.read_page("https://example.com/a")
    record = tools.page_log.find("https://example.com/a")
    assert record is not None
    assert record.final_url == "https://shop.no/final"
    assert len(record.text) > tools.MAX_PAGE_CHARS
    assert len(result) < len(record.text)
    assert len(record.fetched_at) == 16
    tools.page_log.clear()


def test_failed_download_is_not_recorded(monkeypatch):
    monkeypatch.setattr(tools, "_download", _boom)
    tools.page_log.clear()
    tools.read_page("https://example.com/a")
    assert tools.page_log.find("https://example.com/a") is None


def test_find_matches_final_url_and_ignores_www_slash_query():
    log = tools.PageLog()
    log.record(tools.PageRecord("https://a.no/x", "https://www.Shop.no/p/1/?ref=2#top", "t", "2026-01-01 10:00"))
    assert log.find("https://shop.no/p/1") is not None
    assert log.find("https://a.no/x/") is not None
    assert log.find("https://shop.no/p/2") is None


def test_clear_empties_the_log():
    log = tools.PageLog()
    log.record(tools.PageRecord("https://a.no/x", "https://a.no/x", "t", "2026-01-01 10:00"))
    log.clear()
    assert log.find("https://a.no/x") is None


def test_tools_has_only_search_and_read():
    names = {t.tool_name for t in tools.TOOLS}
    assert names == {"search_web", "read_page"}
    assert len(tools.TOOLS) == 2


def test_search_web_stops_at_search_limit(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", lambda query: [])
    tools.research_budget.max_searches = 1
    tools.research_budget.start()
    tools.search_web("sofa")  # first search is allowed
    assert tools.search_web("sofa") == (
        "Limit reached. Stop searching and finish your answer with what you have."
    )
    assert tools.research_budget.cut_short is True


def test_read_page_stops_at_read_limit(monkeypatch):
    monkeypatch.setattr(tools, "_download", _boom)  # must not be reached
    tools.research_budget.max_page_reads = 0
    result = tools.read_page("https://example.com/a")
    assert result.startswith("Limit reached.")


def test_time_limit_stops_tools(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", _boom)  # must not be reached
    tools.research_budget.max_seconds = 0
    assert tools.search_web("sofa").startswith("Limit reached.")


def test_progress_callback_errors_are_ignored(monkeypatch):
    monkeypatch.setattr(tools, "_do_search", lambda query: [])
    calls = []

    def bad_callback(kind, detail):
        calls.append((kind, detail))
        raise RuntimeError("oops")

    tools.research_budget.on_progress = bad_callback
    assert "No results" in tools.search_web("sofa")
    assert calls == [("search", "sofa")]
