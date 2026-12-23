"""Edge-case tests for WishlistStore. Validates: Requirements 1.7, 1.9, 1.10, 2.3, 2.4, 2.7."""

import pytest

from shopping_agent.wishlist_store import WishlistFileError, WishlistStore

BASE = {"name": "Sony TV", "link": "https://example.com/tv", "budget": 5000}


def test_missing_file_is_empty_and_created_on_first_save(tmp_path):
    path = tmp_path / "data" / "wishlist.json"
    store = WishlistStore(path)
    assert store.load() == []
    assert not path.exists()
    store.add(BASE)
    assert path.exists()


def test_invalid_json_raises_and_file_unchanged(tmp_path):
    path = tmp_path / "wishlist.json"
    path.write_bytes(b"{not valid json")
    store = WishlistStore(path)
    with pytest.raises(WishlistFileError):
        store.load()
    with pytest.raises(WishlistFileError):
        store.add(BASE)
    assert path.read_bytes() == b"{not valid json"


@pytest.mark.parametrize("content", ["[]", '{"items": "x"}', '{"version": 1}', "42"])
def test_wrong_shape_json_raises(tmp_path, content):
    path = tmp_path / "wishlist.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(WishlistFileError):
        WishlistStore(path).load()


def test_empty_requirements_stored_as_empty_text(tmp_path):
    store = WishlistStore(tmp_path / "wishlist.json")
    store.add({**BASE, "requirements": ""})
    store.add(BASE)
    items = store.load()
    assert [i.requirements for i in items] == ["", ""]


def test_new_item_status_active(tmp_path):
    item = WishlistStore(tmp_path / "wishlist.json").add(BASE)
    assert item.status == "active"


def test_defaults_priority_medium_timeline_no_rush(tmp_path):
    store = WishlistStore(tmp_path / "wishlist.json")
    store.add(BASE)
    item = store.load()[0]
    assert item.priority == "Medium"
    assert item.timeline == "no rush"


@pytest.mark.parametrize("number", [0, 2, -1])
def test_get_out_of_range_raises_clear_error(tmp_path, number):
    store = WishlistStore(tmp_path / "wishlist.json")
    store.add(BASE)
    with pytest.raises(IndexError, match="No item number"):
        store.get(number)


def test_get_on_empty_wishlist_says_empty(tmp_path):
    with pytest.raises(IndexError, match="empty"):
        WishlistStore(tmp_path / "wishlist.json").get(1)
