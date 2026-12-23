"""Checks that the program does itself, so we do not have to trust the AI.

- Store links must not be price comparison sites.
- Store links must have been opened with read_page.
- A price is "confirmed" only when it is written on that store page.
"""

import re
from urllib.parse import urlparse

from shopping_agent.models import ResearchResult
from shopping_agent.tools import PageLog, normalize_url  # normalize_url is re-exported

__all__ = ["COMPARISON_SITES", "normalize_url", "is_comparison_site", "price_on_page", "check_options"]

# Price comparison and search sites. Add a new site here and it is blocked everywhere.
COMPARISON_SITES = (
    "prisjakt.no",
    "pricerunner.no",
    "pricerunner.com",
    "pricerunner.se",
    "pricerunner.dk",
    "kelkoo.no",
    "idealo.no",
    "prisguide.no",
    "google.com",
    "google.no",
    "bing.com",
    "duckduckgo.com",
)


def _host(url: str) -> str:
    """The web address host in lower case, without "www."."""
    host = (urlparse((url or "").strip()).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def is_comparison_site(url: str) -> bool:
    """True when the host is a listed site or a sub-domain of one."""
    host = _host(url)
    return any(host == site or host.endswith("." + site) for site in COMPARISON_SITES)


def _number_forms(kroner: int) -> set[str]:
    """Write a whole number in all common ways: 7670, "7 670", "7<nbsp>670", "7<thin nbsp>670", "7.670"."""
    digits = str(kroner)
    forms = {digits}
    if kroner >= 1000:
        groups = []
        rest = digits
        while rest:  # split into groups of 3 digits from the right
            groups.insert(0, rest[-3:])
            rest = rest[:-3]
        for separator in (" ", "\u00a0", "\u202f", "."):
            forms.add(separator.join(groups))
    return forms


def _alternatives(forms: set[str]) -> str:
    """Join forms into a regex choice, longest first."""
    return "|".join(re.escape(form) for form in sorted(forms, key=len, reverse=True))


def price_on_page(price: float, text: str) -> bool:
    """True when the price is written in the text as its own number.

    A price with øre (7669.90) also matches the exact form ("7 669,90")
    and the rounded-down and rounded-up whole-krone forms (7 669 and 7 670).
    """
    text = text or ""
    cents = int(round(price * 100))
    has_ore = cents % 100 != 0
    if has_ore:
        floor_kroner = cents // 100
        whole_numbers = {floor_kroner, floor_kroner + 1}
    else:
        whole_numbers = {int(round(price))}

    forms: set[str] = set()
    for kroner in whole_numbers:
        forms |= _number_forms(kroner)

    # Not part of a longer number: no digit before it, and after it
    # either a ",-" / ",00" / ",–" ending, or no digit at all.
    # So "7 6701" and "76700" do not count as 7 670 or 7670.
    pattern = rf"(?<!\d)(?:{_alternatives(forms)})(?:,(?:-|00|\u2013)|(?!\d))"
    if re.search(pattern, text) is not None:
        return True

    if has_ore:
        # Exact form with øre: kroner, "," or ".", exactly two øre digits, no digit after.
        ore = f"{cents % 100:02d}"
        exact = rf"(?<!\d)(?:{_alternatives(_number_forms(cents // 100))})[,.]{ore}(?!\d)"
        return re.search(exact, text) is not None
    return False

def check_options(result: ResearchResult, log: PageLog) -> list[str]:
    """Check every option's store link and price. Returns a list of problems.

    This also sets price_checked_at and price_confirmed from the real page,
    replacing anything the AI wrote there.
    """
    problems: list[str] = []
    for option in result.options:
        record = None
        if is_comparison_site(option.store_link):
            problems.append(
                f"Option '{option.name}': store_link is a price comparison site "
                f"({_host(option.store_link)}). Use the store's own product page."
            )
        else:
            record = log.find(option.store_link)
            if record is None:
                problems.append(
                    f"Option '{option.name}': store_link was not opened with read_page "
                    "in this research. Read the store page."
                )

        if record is not None:
            option.price_checked_at = record.fetched_at
            if option.price is not None:
                option.price_confirmed = price_on_page(option.price, record.text)
            else:
                option.price_confirmed = None
        else:
            # Not verified: the price shows as unknown.
            option.price_checked_at = None
            option.price_confirmed = False if option.price is not None else None
    return problems
