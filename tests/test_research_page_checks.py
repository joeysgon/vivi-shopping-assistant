"""Example tests for the research flow with page checks (no Bedrock, no network).

Validates: Requirements 12.2, 12.3, 13.2, 13.3, 13.5
"""

from shopping_agent import research, texts
from shopping_agent.models import ResearchResult
from shopping_agent.report import render_report, validate_report
from shopping_agent.research import research_item
from shopping_agent.tools import PageLog, PageRecord

from tests.test_research import BUDGET, good_result, make_item

FETCHED = "2026-01-02 10:30"


def read_all(log: PageLog, result: ResearchResult, text: str = "4500 4000 4200 4800") -> None:
    """Simulate read_page being called for every store link of a result."""
    for option in result.options:
        log.record(PageRecord(option.store_link, option.store_link, text, FETCHED))


def patch_run(monkeypatch, log: PageLog, steps):
    """Each step is (result, pages_to_read). Pages are read inside the fake run."""
    prompts: list[str] = []
    queue = list(steps)

    def fake(agent, prompt):
        prompts.append(prompt)
        result, read = queue.pop(0)
        if read:
            read_all(log, result)
        return result

    monkeypatch.setattr(research, "run_structured", fake)
    return prompts


def test_comparison_site_link_gets_one_retry(monkeypatch):
    log = PageLog()
    bad = good_result()
    bad.options[1].store_link = "https://www.prisjakt.no/product.php?p=123"
    fixed = good_result()
    prompts = patch_run(monkeypatch, log, [(bad, True), (fixed, True)])

    result, problems = research_item(make_item(), object(), log)

    assert len(prompts) == 2
    assert "comparison site" in prompts[1]
    assert result is fixed
    assert problems == []


def test_unread_store_link_gets_one_retry(monkeypatch):
    log = PageLog()
    first = good_result()
    fixed = good_result()
    queue = [first, fixed]
    prompts: list[str] = []

    def fake(agent, prompt):
        prompts.append(prompt)
        result = queue.pop(0)
        # First answer: the agent skipped reading the last alternative.
        for option in result.options:
            if result is first and option is result.options[-1]:
                continue
            log.record(PageRecord(option.store_link, option.store_link, "4500 4000 4200 4800", FETCHED))
        return result

    monkeypatch.setattr(research, "run_structured", fake)

    result, problems = research_item(make_item(), object(), log)

    assert len(prompts) == 2
    assert "read_page" in prompts[1]
    assert result is fixed
    assert problems == []


def test_ai_written_price_checked_at_is_replaced(monkeypatch):
    log = PageLog()
    first = good_result()
    for option in first.options:
        option.price_checked_at = "2025-01-24T12:00:00"
    patch_run(monkeypatch, log, [(first, True)])

    result, problems = research_item(make_item(), object(), log)

    assert problems == []
    assert all(o.price_checked_at == FETCHED for o in result.options)


def test_price_not_on_page_is_unknown_in_report_and_validation(monkeypatch):
    texts.set_language("en")
    log = PageLog()
    result = good_result()
    # Alt 1 claims 4000 NOK, but its page does not contain that number.
    # Everything else is over budget, so only Alt 1 would "fit" if it were trusted.
    result.options[0].price = 6000
    result.options[1].price = 4000
    result.options[2].price = 6500
    result.options[3].price = 7000
    result.recommended_index = 0  # cheapest confirmed price
    result.recommendation = "Nothing fits the budget. The original is the cheapest confirmed option."
    prices_text = "6000 6500 7000"

    def fake(agent, prompt):
        read_all(log, result, prices_text)
        return result

    monkeypatch.setattr(research, "run_structured", fake)

    returned, problems = research_item(make_item(), object(), log)

    alt1 = returned.options[1]
    assert alt1.price_confirmed is False
    assert problems == []  # validate_report ignores the unconfirmed 4000
    assert validate_report(returned, BUDGET) == []

    report = render_report(returned, make_item())
    block = report.split("2. " + alt1.name)[1].split("3. ")[0]
    assert "could not be confirmed" in block
    assert f"{texts.REPORT_FITS_BUDGET}: {texts.WORD_UNKNOWN}" in block


def test_research_item_clears_shared_page_log_first(monkeypatch):
    log = PageLog()
    old_url = "https://old.example.com/page"
    log.record(PageRecord(old_url, old_url, "old", "2020-01-01 00:00"))
    assert log.find(old_url) is not None

    seen: list[object] = []

    def fake(agent, prompt):
        seen.append(log.find(old_url))
        result = good_result()
        read_all(log, result)
        return result

    monkeypatch.setattr(research, "run_structured", fake)
    research_item(make_item(), object(), log)

    assert seen == [None]
    assert log.find(old_url) is None
