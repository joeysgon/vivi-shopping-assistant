"""Report helpers: budget fit, report checking and report printing.

This file will also hold `validate_report` and `render_report`.
They are added in later tasks, so new functions go below the existing ones.
"""

from typing import Literal


def budget_fit(price: float | None, budget: float) -> Literal["yes", "no", "unknown"]:
    """Say whether a price fits the budget: "yes", "no" or "unknown"."""
    # Plain Python does the maths here, never the AI.
    if price is None:
        # No price was found, so we cannot say.
        return "unknown"
    if price <= budget:
        return "yes"
    return "no"


# --- validate_report ---

import re

from shopping_agent.models import Option, ResearchResult


def effective_price(option: Option) -> float | None:
    """The price we trust: None unless it was confirmed on the store page."""
    # price_confirmed None (not checked) still counts, so old behaviour is kept.
    if option.price is None or option.price_confirmed is False:
        return None
    return option.price


def count_sentences(text: str) -> int:
    """Count sentences: split on . ! ? followed by space or end of text."""
    # A dot inside a number like 5.490 is not followed by a space, so it is kept.
    parts = re.split(r"[.!?]+(?:\s+|$)", text.strip())
    return len([p for p in parts if p.strip()])


def says_nothing_fits(text: str) -> bool:
    """Simple check: the text mentions "budget" plus a word like none/nothing/over."""
    lower = text.lower()
    words = ("no option", "none", "nothing", "over")
    if "budget" in lower and any(w in lower for w in words):
        return True
    # Norwegian: "budsjett" with "ingen", "ingenting" or "over".
    return "budsjett" in lower and any(w in lower for w in ("ingen", "ingenting", "over"))


def validate_report(result: ResearchResult, budget: float) -> list[str]:
    """Check a research result. Returns a list of problems ([] means OK)."""
    problems: list[str] = []
    options = result.options
    alternatives = [o for o in options if not o.is_original]

    # 1. Exactly one original option.
    if sum(o.is_original for o in options) != 1:
        problems.append("There must be exactly one option with is_original=True.")

    # 2. At least 3 alternatives, or a note that explains why not.
    if len(alternatives) < 3 and not (result.shortfall_note or "").strip():
        problems.append("Fewer than 3 alternatives and no shortfall_note.")

    # 3. recommended_index must point at an option. Stop here if it does not,
    #    because the next checks need the recommended option.
    index = result.recommended_index
    valid_index = 0 <= index < len(options)
    if not valid_index:
        problems.append(f"recommended_index {index} is not a valid option index.")

    # 4. The recommendation is short.
    if count_sentences(result.recommendation) > 5:
        problems.append("The recommendation has more than 5 sentences.")

    # 5 and 6. The recommendation must respect the budget.
    if valid_index:
        recommended = options[index]
        fits = [budget_fit(effective_price(o), budget) for o in options]
        if "yes" in fits:
            if budget_fit(effective_price(recommended), budget) != "yes":
                problems.append("An option fits the budget but the recommended one does not.")
        else:
            known = [effective_price(o) for o in options if effective_price(o) is not None]
            if known:
                if effective_price(recommended) is None or effective_price(recommended) != min(known):
                    problems.append("Nothing fits the budget, so the lowest price must be recommended.")
                if not says_nothing_fits(result.recommendation):
                    problems.append("The recommendation must say that nothing fits the budget.")

    # 7. Every alternative explains itself.
    for o in alternatives:
        if not (o.why_consider or "").strip():
            problems.append(f"Alternative '{o.name}' has no why_consider.")
        if o.better_value is None:
            problems.append(f"Alternative '{o.name}' has no better_value.")

    return problems


# --- render_report ---

from shopping_agent import texts
from shopping_agent.models import WishlistItem


def format_price(price: float | None, currency: str) -> str:
    """Format a price like "5 490 kr", or "unknown" when there is no price."""
    if price is None:
        return texts.WORD_UNKNOWN
    # Whole numbers have no decimals; others get two.
    number = f"{price:,.0f}" if float(price).is_integer() else f"{price:,.2f}"
    number = number.replace(",", " ")
    unit = "kr" if currency.upper() == "NOK" else currency
    return f"{number} {unit}"


def yes_no_unknown(value: bool | None) -> str:
    """Turn True/False/None into "yes"/"no"/"unknown"."""
    if value is None:
        return texts.WORD_UNKNOWN
    return texts.WORD_YES if value else texts.WORD_NO


def fit_word(fit: str) -> str:
    """Show "yes"/"no"/"unknown" from budget_fit in the current language."""
    return {"yes": texts.WORD_YES, "no": texts.WORD_NO}.get(fit, texts.WORD_UNKNOWN)


def render_option(number: int, option: Option, budget: float) -> list[str]:
    """Build the text lines for one option. Every option uses the same layout."""
    title = f"{number}. {option.name}"
    if option.is_original:
        title += f" [{texts.REPORT_YOUR_PRODUCT}]"
    lines = [title]
    # A price that was not found on the store page is shown as not confirmed.
    price = effective_price(option)
    if option.price is not None and price is None:
        price_text = texts.PRICE_NOT_CONFIRMED
    else:
        price_text = format_price(price, option.currency)
    lines.append(f"   {texts.REPORT_PRICE}: {price_text}")
    lines.append(f"   {texts.REPORT_STORE}: {option.store_name}")
    lines.append(f"   {texts.REPORT_LINK}: {option.store_link}")
    if option.price_checked_at:
        lines.append(f"   {texts.REPORT_PRICE_CHECKED}: {option.price_checked_at}")
    if option.stock_status:
        lines.append(f"   {texts.REPORT_STOCK}: {option.stock_status}")
    if option.delivery_info:
        lines.append(f"   {texts.REPORT_DELIVERY}: {option.delivery_info}")
    lines.append(f"   {texts.REPORT_PROS}:")
    lines.extend(f"     + {pro}" for pro in option.pros)
    lines.append(f"   {texts.REPORT_CONS}:")
    lines.extend(f"     - {con}" for con in option.cons)
    # Budget fit is calculated here in Python, never taken from the AI.
    lines.append(f"   {texts.REPORT_FITS_BUDGET}: {fit_word(budget_fit(price, budget))}")
    if not option.is_original:
        lines.append(
            f"   {texts.REPORT_WHY_CONSIDER}: {option.why_consider or texts.WORD_UNKNOWN}"
        )
        lines.append(
            f"   {texts.REPORT_BETTER_VALUE}: {yes_no_unknown(option.better_value)}"
        )
    return lines


def render_report(result: ResearchResult, item: WishlistItem, cut_short: bool = False) -> str:
    """Build the full report as plain text for the terminal.

    cut_short=True adds a note that a limit stopped the research early.
    """
    lines = [
        f"{texts.REPORT_TITLE}: {item.name}",
        f"{texts.REPORT_BUDGET}: {format_price(item.budget, 'NOK')}",
        "",
    ]
    for number, option in enumerate(result.options, start=1):
        lines.extend(render_option(number, option, item.budget))
        lines.append("")
    if result.shortfall_note:
        lines.append(result.shortfall_note)
        lines.append("")
    if cut_short:
        lines.append(texts.CUT_SHORT_NOTE)
    lines.append(texts.PRICE_NOTE)
    lines.append("")

    # The recommendation comes last. recommended_index is 0-based; show it 1-based.
    lines.append(texts.REPORT_RECOMMENDATION_TITLE)
    index = result.recommended_index
    if 0 <= index < len(result.options):
        lines.append(f"{texts.REPORT_RECOMMENDED}: {index + 1}. {result.options[index].name}")
    else:
        lines.append(texts.REPORT_NO_RECOMMENDATION)
    lines.append(result.recommendation)
    return "\n".join(lines)