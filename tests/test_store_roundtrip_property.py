"""Property test: an item saved by one store is loaded unchanged by a new store."""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.wishlist_store import WishlistStore

# Text with Norwegian letters and other unicode. Surrogates can't be written as UTF-8.
_NORWEGIAN = "æøåÆØÅ"
_text = st.text(
    alphabet=st.one_of(
        st.sampled_from(_NORWEGIAN),
        st.characters(blacklist_categories=("Cs",)),
    ),
    max_size=40,
)
_name = _text.filter(lambda s: s.strip() != "")
_link = st.builds(
    lambda scheme, rest: f"{scheme}://{rest}",
    st.sampled_from(["http", "https"]),
    st.text(alphabet="abcdefghijklmnopqrstuvwxyzæøå0123456789.-/", min_size=1, max_size=30),
)
_budget = st.floats(
    min_value=0.01, max_value=1_000_000, allow_nan=False, allow_infinity=False
)
_currency = st.sampled_from(["NOK", "USD", "EUR", "SEK"])
_priority = st.sampled_from(["Low", "Medium", "High"])
_timeline = st.sampled_from(["ASAP", "within 3 months", "within 6 months", "no rush"])


# Feature: shopping-assistant-mvp, Property 1: Wishlist round trip
# **Validates: Requirements 1.2, 2.1, 2.2, 2.5, 2.6, 2.7, 11.6**
@settings(max_examples=100, deadline=None)
@given(
    name=_name,
    link=_link,
    budget=_budget,
    currency=_currency,
    requirements=_text,
    priority=_priority,
    timeline=_timeline,
)
def test_wishlist_round_trip(
    name, link, budget, currency, requirements, priority, timeline
):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data" / "wishlist.json"
        added = WishlistStore(path).add(
            name=name,
            link=link,
            budget=budget,
            currency=currency,
            requirements=requirements,
            priority=priority,
            timeline=timeline,
        )

        loaded = WishlistStore(path).load()

    assert len(loaded) == 1
    item = loaded[0]
    assert item.name == name
    assert item.link == link
    assert item.budget == budget
    assert item.currency == currency
    assert item.requirements == requirements
    assert item.priority == priority
    assert item.timeline == timeline
    assert item.status == "active"
    assert item.id
    assert item.created_at
    assert item == added
