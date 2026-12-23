# Feature: shopping-dashboard-ui, Property 5: Purchases round trip and effects
"""Property test: purchases survive save/reload and the store-level status effects hold."""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from hypothesis import given, settings, strategies as st

from shopping_agent.purchase_store import PurchaseStore
from shopping_agent.wishlist_store import WishlistStore

_ALPHABET = st.sampled_from(list("abcdefghijklmnopqrstuvwxyzABCXYZ0123456789æøåÆØÅ -&."))
text_st = st.text(alphabet=_ALPHABET, min_size=1, max_size=30).filter(lambda s: s.strip())
store_st = text_st
product_st = text_st
price_st = st.floats(min_value=0.01, max_value=1_000_000, allow_nan=False, allow_infinity=False)
date_st = st.dates(min_value=date(2000, 1, 1), max_value=date.today()).map(lambda d: d.isoformat())

SETTINGS = settings(max_examples=100, deadline=None)


def _new_item(wl: WishlistStore, name: str):
    return wl.add(name=name.strip() or "x", link="https://example.com/p", budget=100.0)


@settings(max_examples=100, deadline=None)
@given(store=store_st, price=price_st, day=date_st, product=product_st)
def test_purchase_round_trip(store, price, day, product):
    """**Validates: Requirements 5.5, 5.10, 15.3**"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "purchases.json"
        rec = PurchaseStore(path).add("item-1", product, store, price, day)
        loaded = PurchaseStore(path).all()
        assert loaded == [rec]
        got = loaded[0]
        assert got.store_name == store.strip()
        assert got.price == price
        assert got.purchased_on == day
        assert got.product_name == product
        assert got.currency == "NOK"
        assert got.receipt is None
        assert got.id and got.created_at


@settings(max_examples=100, deadline=None)
@given(store=store_st, price=price_st, day=date_st, product=product_st)
def test_purchase_status_effects(store, price, day, product):
    """**Validates: Requirements 5.5, 5.10, 15.3**"""
    with tempfile.TemporaryDirectory() as tmp:
        wl = WishlistStore(Path(tmp) / "wishlist.json")
        ps = PurchaseStore(Path(tmp) / "purchases.json")
        item = _new_item(wl, product)
        rec = ps.add(item.id, product, store, price, day)
        wl.set_status(item.id, "purchased")
        assert WishlistStore(wl.path).get_by_id(item.id).status == "purchased"
        assert PurchaseStore(ps.path).for_item(item.id) == [rec]

        ps.remove(rec.id)
        wl.set_status(item.id, "active")
        assert WishlistStore(wl.path).get_by_id(item.id).status == "active"
        assert PurchaseStore(ps.path).all() == []


@settings(max_examples=100, deadline=None)
@given(
    store=store_st, price=price_st, day=date_st, product=product_st,
    store2=store_st, price2=price_st, day2=date_st,
)
def test_purchase_update_round_trip(store, price, day, product, store2, price2, day2):
    """**Validates: Requirements 5.5, 5.10, 15.3**"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "purchases.json"
        ps = PurchaseStore(path)
        rec = ps.add("item-1", product, store, price, day)
        updated = ps.update(rec.id, store_name=store2, price=price2, purchased_on=day2)
        got = PurchaseStore(path).get(rec.id)
        assert got == updated
        assert got.store_name == store2.strip()
        assert got.price == price2
        assert got.purchased_on == day2
        assert got.id == rec.id and got.created_at == rec.created_at
