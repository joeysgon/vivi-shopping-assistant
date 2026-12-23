"""Property test: the wishlist listing shows every item with its details."""

from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.main import format_wishlist
from shopping_agent.models import WishlistItem

# Single-line text: no control characters, line/paragraph separators or surrogates.
_line_text = st.text(
    alphabet=st.one_of(
        st.sampled_from("æøåÆØÅ"),
        st.characters(blacklist_categories=("Cc", "Cs", "Zl", "Zp")),
    ),
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip() != "")

_item = st.builds(
    WishlistItem,
    id=st.uuids().map(str),
    name=_line_text,
    link=st.just("https://example.com/p"),
    budget=st.floats(min_value=0.01, max_value=1_000_000, allow_nan=False,
                     allow_infinity=False),
    currency=st.sampled_from(["NOK", "USD", "EUR", "SEK"]),
    requirements=_line_text,
    priority=st.sampled_from(["Low", "Medium", "High"]),
    timeline=st.sampled_from(["ASAP", "within 3 months", "within 6 months", "no rush"]),
    created_at=st.just("2024-01-01T00:00:00+00:00"),
)


# Feature: shopping-assistant-mvp, Property 4: Wishlist listing shows every item
# **Validates: Requirements 3.1**
@settings(max_examples=100, deadline=None)
@given(items=st.lists(_item, min_size=1, max_size=10))
def test_wishlist_listing_shows_every_item(items):
    output = format_wishlist(items)
    lines = output.split("\n")

    assert len(lines) == len(items)
    for number, (item, line) in enumerate(zip(items, lines), start=1):
        assert line.startswith(f"{number}.")
        assert item.name in line
        assert f"{item.budget:g}" in line  # same format main.py prints
        assert item.currency in line
        assert item.priority in line
        assert item.timeline in line
