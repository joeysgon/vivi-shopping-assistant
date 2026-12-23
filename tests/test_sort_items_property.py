"""Property test for sorting the wishlist."""

from datetime import datetime

from hypothesis import given, settings, strategies as st

from shopping_agent.models import WishlistItem
from shopping_agent.summary import sort_items

RANK = {"High": 0, "Medium": 1, "Low": 2}

_dates = st.datetimes(
    min_value=datetime(2000, 1, 1), max_value=datetime(2099, 12, 31)
).map(lambda d: d.replace(microsecond=0).isoformat())


@st.composite
def wishlists(draw):
    n = draw(st.integers(min_value=0, max_value=15))
    items = []
    for i in range(n):
        items.append(
            WishlistItem(
                id=f"id-{i}",
                name=f"item {i}",
                link="https://example.com",
                budget=100.0,
                priority=draw(st.sampled_from(["Low", "Medium", "High"])),
                created_at=draw(_dates),
            )
        )
    return items


# Feature: shopping-dashboard-ui, Property 11: Sorting the wishlist
# **Validates: Requirements 13.3**
@settings(max_examples=200)
@given(items=wishlists())
def test_sorting_the_wishlist(items):
    before = list(items)
    snapshot = [i.model_dump() for i in items]

    by_priority = sort_items(items, "priority")
    by_created = sort_items(items, "created")

    # Input not modified.
    assert items == before
    assert [i.model_dump() for i in items] == snapshot

    # Permutations of the input.
    assert sorted(i.id for i in by_priority) == sorted(i.id for i in items)
    assert sorted(i.id for i in by_created) == sorted(i.id for i in items)

    # Priority order, then newest first within equal priority.
    for a, b in zip(by_priority, by_priority[1:]):
        assert RANK[a.priority] <= RANK[b.priority]
        if a.priority == b.priority:
            assert a.created_at >= b.created_at

    # Created: newest first.
    for a, b in zip(by_created, by_created[1:]):
        assert a.created_at >= b.created_at
