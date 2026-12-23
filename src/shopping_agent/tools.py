"""Tools the research agent can use: search the web and read a page.

These tools only READ. No tool can buy anything or send anything.
"""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from strands import tool

MAX_RESULTS = 8          # how many search results to return
MAX_PAGE_CHARS = 8000    # cut page text to this length
REQUEST_TIMEOUT = 15.0   # seconds
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _do_search(query: str) -> list[dict]:
    """Run the web search. Tests can replace this function with a fake."""
    from ddgs import DDGS

    # region "no-no" prefers Norwegian results
    return list(DDGS().text(query, region="no-no", max_results=MAX_RESULTS))


@dataclass
class PageRecord:
    """One page that read_page downloaded."""

    url: str          # the address the agent asked for
    final_url: str    # the address after redirects
    text: str         # the FULL page text (not cut)
    fetched_at: str   # local time of download, "2026-12-20 14:05"


def normalize_url(url: str) -> str:
    """Make an address easy to compare: no www, no trailing slash, no query or fragment."""
    parsed = urlparse((url or "").strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/")
    return f"{host}{path}"


class PageLog:
    """Remembers the pages read during one research run."""

    def __init__(self) -> None:
        self._records: list[PageRecord] = []

    def clear(self) -> None:
        self._records.clear()

    def record(self, record: PageRecord) -> None:
        self._records.append(record)

    def find(self, url: str) -> PageRecord | None:
        """Return the latest record whose url or final_url matches, or None."""
        wanted = normalize_url(url)
        for record in reversed(self._records):  # latest first
            if wanted in (normalize_url(record.url), normalize_url(record.final_url)):
                return record
        return None


# One shared log. research_item clears it at the start of a run.
page_log = PageLog()


LIMIT_MESSAGE = "Limit reached. Stop searching and finish your answer with what you have."


@dataclass
class ResearchBudget:
    """Limits for one research run: time, number of searches, number of page reads.

    If start() was never called, the first allow() starts the clock (auto-start),
    so the tools also work without any setup.
    """

    max_seconds: float = 360
    max_page_reads: int = 20
    max_searches: int = 25
    started_at: float | None = None   # time.monotonic() at start
    page_reads: int = 0
    searches: int = 0
    cut_short: bool = False           # True once a limit stopped a tool call
    # Called as on_progress(kind, detail): kind is "search" or "read",
    # detail is the query or the host. Set by main.py.
    on_progress: Callable[[str, str], None] | None = None
    # The lock makes allow() safe when several threads use the budget.
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def configure(self, max_seconds: float, max_page_reads: int, max_searches: int) -> None:
        """Change the limits. Used by main.py so the tools (which share one
        budget object) see the limits from the settings."""
        with self._lock:
            self.max_seconds = max_seconds
            self.max_page_reads = max_page_reads
            self.max_searches = max_searches

    def start(self) -> None:
        """Reset the counters and start the clock."""
        with self._lock:
            self.started_at = time.monotonic()
            self.page_reads = 0
            self.searches = 0
            self.cut_short = False

    def elapsed(self) -> float:
        """Seconds since start (0 if not started)."""
        if self.started_at is None:
            return 0.0
        return time.monotonic() - self.started_at

    def allow(self, kind: str) -> bool:
        """Return True and count the call, or False (and set cut_short) if a limit is reached."""
        with self._lock:
            if self.started_at is None:
                self.started_at = time.monotonic()  # auto-start on first use
            if self.elapsed() >= self.max_seconds:
                self.cut_short = True
                return False
            if kind == "search":
                if self.searches >= self.max_searches:
                    self.cut_short = True
                    return False
                self.searches += 1
            else:
                if self.page_reads >= self.max_page_reads:
                    self.cut_short = True
                    return False
                self.page_reads += 1
            return True

    def progress(self, kind: str, detail: str) -> None:
        """Tell the progress callback what is about to happen. Errors are ignored."""
        callback = self.on_progress
        if callback is None:
            return
        try:
            callback(kind, detail)
        except Exception:
            pass  # a broken callback must never stop the research


# One shared budget. research_item starts it at the beginning of a run.
research_budget = ResearchBudget()


def _download(url: str) -> tuple[str, str]:
    """Download a page. Returns (html, final_url). Tests can replace this function."""
    response = httpx.get(
        url,
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "nb-NO,nb;q=0.9,en;q=0.8"},
    )
    response.raise_for_status()
    return response.text, str(response.url)


@tool
def search_web(query: str) -> str:
    """Search the web (free, no account). Returns title, link and snippet for up to 8 results.

    Args:
        query: What to search for. Prefer Norwegian shops and price sites.
    """
    if not research_budget.allow("search"):
        return LIMIT_MESSAGE
    research_budget.progress("search", query)
    try:
        results = _do_search(query)
    except Exception as error:  # never raise to the agent
        return f"Search failed: {error}. Try a different query."

    if not results:
        return "No results found. Try a different query."

    lines = []
    for number, result in enumerate(results[:MAX_RESULTS], start=1):
        title = result.get("title", "")
        link = result.get("href") or result.get("link", "")
        snippet = result.get("body") or result.get("snippet", "")
        lines.append(f"{number}. {title}\n   Link: {link}\n   Snippet: {snippet}")
    return "\n".join(lines)


@tool
def read_page(url: str) -> str:
    """Download a web page and return its text (cut to a safe length). Only http/https.

    Args:
        url: The full web address of the page to read.
    """
    if not research_budget.allow("read"):
        return LIMIT_MESSAGE
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return "Cannot read this page: the link must start with http:// or https://."

    research_budget.progress("read", parsed.netloc)
    try:
        html, final_url = _download(url.strip())
        fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    except Exception as error:  # never raise to the agent
        return f"Could not read the page: {error}"

    try:
        soup = BeautifulSoup(html, "html.parser")
        # Remove code and styling so only visible text is left.
        for tag in soup(["script", "style"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
    except Exception as error:
        return f"Could not read the page text: {error}"

    # Drop empty lines and extra spaces.
    lines = [" ".join(line.split()) for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)

    if not text:
        return "The page had no readable text."

    # Keep the FULL text in the log; the agent only gets the cut version.
    page_log.record(PageRecord(url.strip(), final_url, text, fetched_at))
    if len(text) > MAX_PAGE_CHARS:
        text = text[:MAX_PAGE_CHARS] + "\n[Text cut: page is longer.]"
    return text


# The list given to the agent. More tools can be added here later.
TOOLS = [search_web, read_page]
