"""Data shapes used by the shopping assistant.

A "model" here is a Python class that describes what fields a piece of data
has and what type each field must be. Pydantic checks the types for us.
"""

from typing import Literal

from pydantic import BaseModel


class WishlistItem(BaseModel):
    """One thing you want to buy. Saved in wishlist.json."""

    id: str  # unique id (uuid4 text), made when the item is added
    name: str  # what you want to buy, e.g. "Sony TV"
    link: str  # product page address, http or https
    budget: float  # most you want to pay, greater than 0
    currency: str = "NOK"  # money type for the budget; NOK by default
    requirements: str = ""  # must-have features, free text (can be empty)
    priority: Literal["Low", "Medium", "High"] = "Medium"  # how much you want it
    timeline: Literal["ASAP", "within 3 months", "within 6 months", "no rush"] = (
        "no rush"  # when you want to buy it
    )
    # "active" = still want it, "purchased" = already bought.
    status: Literal["active", "purchased"] = "active"
    created_at: str  # when the item was added, ISO date and time


class Option(BaseModel):
    """One product the agent found: the original or an alternative."""

    name: str  # product name
    is_original: bool  # True for the product from your link, False for alternatives
    price: float | None  # price in `currency`; None means the price is unknown
    currency: str = "NOK"  # money type for the price
    store_name: str  # shop that sells it
    store_link: str  # address of the product page in that shop
    price_checked_at: str | None  # when the price was read (ISO date and time)
    stock_status: str | None  # for example "in stock"; None if not found
    delivery_info: str | None  # delivery time or cost; None if not found
    pros: list[str]  # good points
    cons: list[str]  # bad points
    why_consider: str | None  # why this alternative is worth a look (alternatives only)
    better_value: bool | None  # is it better value than the original? (alternatives only)
    price_confirmed: bool | None = None  # set by verify.py, never by the AI


class ResearchResult(BaseModel):
    """What the agent returns after researching one wishlist item."""

    options: list[Option]  # the original first, then the alternatives
    shortfall_note: str | None  # explains why there are fewer than 3 alternatives
    recommended_index: int  # position in `options` of the recommended choice
    recommendation: str  # short advice, at most 5 sentences
