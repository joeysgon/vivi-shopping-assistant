"""Checks for the answers the user types when adding a wishlist item.

Every function takes the typed text and returns a clean value.
If the text is not good, it raises ValueError with a friendly message.
"""

import math
import re
from urllib.parse import urlparse

from shopping_agent import texts

PRIORITIES = ("Low", "Medium", "High")
TIMELINES = ("ASAP", "within 3 months", "within 6 months", "no rush")


def validate_name(text: str) -> str:
    """Remove extra spaces around the name. An empty name is not allowed."""
    name = (text or "").strip()
    if not name:
        raise ValueError("The name cannot be empty. Please type what you want to buy.")
    return name


def validate_link(text: str) -> str:
    """Only accept web addresses that start with http:// or https:// and have a host."""
    link = (text or "").strip()
    try:
        parsed = urlparse(link)
        ok = (
            parsed.scheme.lower() in ("http", "https")
            and bool(parsed.hostname)
            and not any(ch.isspace() for ch in link)
        )
    except ValueError:  # urlparse can fail on odd input
        ok = False
    if not ok:
        raise ValueError(
            "That does not look like a web link. "
            "Please type a full address starting with http:// or https://"
        )
    return link


def validate_budget(text: str) -> float:
    """Turn the typed budget into a number greater than 0.

    Accepts "8000", "8000.50", "8000,50" and "8 000".
    """
    message = "The budget must be a number greater than 0, for example 8000."
    cleaned = re.sub(r"\s+", "", text or "")  # "8 000" -> "8000"
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")  # comma as decimal point
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError(message) from None
    if math.isnan(value) or math.isinf(value) or value <= 0:
        raise ValueError(message)
    return value


def _match_choice(text: str, choices: tuple[str, ...], message: str) -> str:
    """Find the choice that matches the text, ignoring upper/lower case."""
    wanted = " ".join((text or "").split()).lower()
    for choice in choices:
        if choice.lower() == wanted:
            return choice  # return the official spelling
    raise ValueError(message)


def _match_norwegian(text: str, words: dict[str, str]) -> str | None:
    """Find the English value whose Norwegian word matches the text."""
    wanted = " ".join((text or "").split()).lower()
    for value, word in words.items():
        if word.lower() == wanted:
            return value
    return None


def validate_priority(text: str) -> str:
    """Accept Low, Medium or High (or the Norwegian words) in any letter case."""
    found = _match_norwegian(text, texts.PRIORITY_WORDS["no"])
    if found:
        return found
    return _match_choice(
        text, PRIORITIES, "Priority must be one of: Low, Medium, High."
    )


def validate_timeline(text: str) -> str:
    """Accept the timeline words in English or Norwegian, in any letter case."""
    found = _match_norwegian(text, texts.TIMELINE_WORDS["no"])
    if found:
        return found
    return _match_choice(
        text,
        TIMELINES,
        "Timeline must be one of: ASAP, within 3 months, within 6 months, no rush.",
    )
