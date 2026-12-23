"""Tests for WishlistStore update, remove, set_status and get_by_id.

Validates: Requirements 4.4, 4.5, 9.4, 15.8.
"""

import pytest

from shopping_agent.wishlist_store import (
    ItemNotFoundError,
    WishlistFileError,
    WishlistStore,
)

BASE = {"name": "Sony TV", "link": "https://example.com/tv", "budget": 5000}


@pytest.fixture
def store(tmp_path):
    return WishlistStore(tmp_path / "wishlist.json")


def test_update_changes_allowed_fields_and_persists(store):
    item = store.add(BASE)
    updated = store.update(
        item.id,
        name="  LG TV ",
        link="https://example.com/lg",
        budget="6 000",
        requirements="OLED",
        priority="high",
        timeline="asap",
    )
    assert updated.name == "LG TV"
    assert updated.budget == 6000
    assert updated.priority == "High"
    assert updated.timeline == "ASAP"
    reloaded = store.get_by_id(item.id)
    assert reloaded == updated
    assert (reloaded.id, reloaded.status, reloaded.created_at) == (
        item.id,
        "active",
        item.created_at,
    )


def test_update_invalid_value_raises_and_file_unchanged(store):
    item = store.add(BASE)
    before = store.path.read_bytes()
    with pytest.raises(ValueError):
        store.update(item.id, name="New", budget="-5")
    with pytest.raises(ValueError):
        store.update(item.id, link="not a link")
    assert store.path.read_bytes() == before


def test_update_unknown_key_raises(store):
    item = store.add(BASE)
    for key in ("id", "status", "created_at", "colour"):
        with pytest.raises(ValueError):
            store.update(item.id, **{key: "x"})


def test_unknown_id_raises(store):
    store.add(BASE)
    with pytest.raises(ItemNotFoundError):
        store.get_by_id("nope")
    with pytest.raises(ItemNotFoundError):
        store.update("nope", name="X")
    with pytest.raises(ItemNotFoundError):
        store.remove("nope")
    with pytest.raises(ItemNotFoundError):
        store.set_status("nope", "purchased")


def test_remove_deletes_and_persists(store):
    a = store.add(BASE)
    b = store.add({**BASE, "name": "Other"})
    store.remove(a.id)
    assert [i.id for i in WishlistStore(store.path).load()] == [b.id]


def test_set_status_round_trip_and_survives_reload(store):
    item = store.add(BASE)
    assert store.set_status(item.id, "purchased").status == "purchased"
    assert WishlistStore(store.path).get_by_id(item.id).status == "purchased"
    store.set_status(item.id, "active")
    assert store.get_by_id(item.id).status == "active"
    with pytest.raises(ValueError):
        store.set_status(item.id, "gone")


def test_corrupt_file_raises_and_stays_unchanged(tmp_path):
    path = tmp_path / "wishlist.json"
    path.write_bytes(b"{broken")
    store = WishlistStore(path)
    calls = [
        lambda: store.get_by_id("x"),
        lambda: store.update("x", name="Y"),
        lambda: store.remove("x"),
        lambda: store.set_status("x", "purchased"),
    ]
    for call in calls:
        with pytest.raises(WishlistFileError):
            call()
    assert path.read_bytes() == b"{broken"
