"""Example tests for research.py using a patched run_structured (no Bedrock)."""

import pytest
from botocore.exceptions import ClientError

from shopping_agent import research
from shopping_agent.models import Option, ResearchResult, WishlistItem
from shopping_agent.report import validate_report
from shopping_agent.research import ResearchError, build_prompt, research_item
from shopping_agent.tools import PageLog, PageRecord

BUDGET = 5000.0


def make_item() -> WishlistItem:
    return WishlistItem(
        id="1",
        name="Sony TV",
        link="https://example.com/sony-tv",
        budget=BUDGET,
        requirements="55 inch, HDMI 2.1",
        created_at="2024-01-01T00:00:00",
    )


def make_option(name: str, price: float | None, original: bool = False) -> Option:
    return Option(
        name=name,
        is_original=original,
        price=price,
        store_name="Store",
        store_link="https://example.com/" + name.replace(" ", "-"),
        price_checked_at="2024-01-01T00:00:00",
        stock_status="in stock",
        delivery_info=None,
        pros=["good"],
        cons=["bad"],
        why_consider=None if original else "Cheaper",
        better_value=None if original else True,
    )


def good_result() -> ResearchResult:
    return ResearchResult(
        options=[
            make_option("Original", 4500, original=True),
            make_option("Alt 1", 4000),
            make_option("Alt 2", 4200),
            make_option("Alt 3", 4800),
        ],
        shortfall_note=None,
        recommended_index=1,
        recommendation="Alt 1 is the best choice. It fits the budget.",
    )


def bad_result() -> ResearchResult:
    result = good_result()
    result.recommended_index = 99
    return result


class KeepLog(PageLog):
    """A log that keeps its records: research_item clears the log at the start."""

    def clear(self) -> None:
        pass


def fake_log() -> PageLog:
    """A page log where every store link was "read" and shows all the prices."""
    log = KeepLog()
    for option in good_result().options:
        text = "4500 4000 4200 4800"
        log.record(PageRecord(option.store_link, option.store_link, text, "2024-01-01 12:00"))
    return log


def patch_run(monkeypatch, outcomes):
    """Patch run_structured to return/raise each outcome in turn; record prompts."""
    prompts: list[str] = []
    queue = list(outcomes)

    def fake(agent, prompt):
        prompts.append(prompt)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(research, "run_structured", fake)
    return prompts


def test_build_prompt_contains_item_fields():
    item = make_item()
    prompt = build_prompt(item)
    assert item.name in prompt
    assert item.link in prompt
    assert "5000" in prompt
    assert item.requirements in prompt


def test_valid_first_result_no_retry(monkeypatch):
    first = good_result()
    prompts = patch_run(monkeypatch, [first])
    result, problems = research_item(make_item(), object(), fake_log())
    assert result is first
    assert problems == []
    assert len(prompts) == 1


def test_one_retry_with_problems_listed(monkeypatch):
    assert validate_report(bad_result(), BUDGET)
    fixed = good_result()
    prompts = patch_run(monkeypatch, [bad_result(), fixed])
    result, problems = research_item(make_item(), object(), fake_log())
    assert result is fixed
    assert problems == []
    assert len(prompts) == 2
    for p in validate_report(bad_result(), BUDGET):
        assert f"- {p}" in prompts[1]


def test_remaining_problems_returned_after_bad_retry(monkeypatch):
    prompts = patch_run(monkeypatch, [bad_result(), bad_result()])
    result, problems = research_item(make_item(), object(), fake_log())
    assert len(prompts) == 2  # never more than one retry
    assert problems == validate_report(result, BUDGET)  # links were all read
    assert problems


def client_error(code: str, message: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": message}}, "Converse")


@pytest.mark.parametrize(
    "exc",
    [
        client_error("AccessDeniedException", "You don't have access to the model"),
        client_error("ValidationException", "Your account is being verified"),
    ],
)
def test_access_errors_have_bedrock_help(monkeypatch, exc):
    patch_run(monkeypatch, [exc])
    with pytest.raises(ResearchError) as info:
        research_item(make_item(), object(), fake_log())
    assert "eu-central-1" in str(info.value)


def test_other_exception_becomes_research_error(monkeypatch):
    patch_run(monkeypatch, [RuntimeError("boom")])
    with pytest.raises(ResearchError) as info:
        research_item(make_item(), object(), fake_log())
    assert "boom" in str(info.value)
    assert "eu-central-1" not in str(info.value)
