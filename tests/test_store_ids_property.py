"""Property test: every item added to a WishlistStore gets a distinct id.

Validates: Requirements 1.3
"""

import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from shopping_agent.wishlist_store import WishlistStore

# Feature: shopping-assistant-mvp, Property 2: Ids are unique

text = st.text(min_size=1, max_size=20).filter(lambda s: s.strip())

valid_items = st.fixed_dictionaries(
    {
        "name": text,
        "link": st.sampled_from(["http://example.com/a", "https://shop.no/p/1"]),
        "budget": st.floats(min_value=0.01, max_value=1_000_000, allow_nan=False),
        "currency": st.sampled_from(["NOK", "USD", "EUR"]),
        "requirements": st.text(max_size=30),
        "priority": st.sampled_from(["Low", "Medium", "High"]),
        "timeline": st.sampled_from(
            ["ASAP", "within 3 months", "within 6 months", "no rush"]
        ),
    }
)


@settings(max_examples=100, deadline=None)
@given(items=st.lists(valid_items, min_size=1, max_size=15))
def test_ids_are_unique(items):
    with tempfile.TemporaryDirectory() as tmp:
        store = WishlistStore(Path(tmp) / "wishlist.json")
        returned_ids = [store.add(item).id for item in items]
        stored_ids = [i.id for i in store.load()]
        reloaded_ids = [i.id for i in WishlistStore(store.path).load()]

        assert len(set(returned_ids)) == len(items)
        assert len(stored_ids) == len(items)
        assert len(set(stored_ids)) == len(stored_ids)
        assert len(set(reloaded_ids)) == len(reloaded_ids)
        assert reloaded_ids == stored_ids == returned_ids
