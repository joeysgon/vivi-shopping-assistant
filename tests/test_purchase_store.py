"""Tests for purchase_store.py."""

from datetime import date

import pytest

from shopping_agent.purchase_store import (
    PurchaseFileError,
    PurchaseStore,
    PurchaseValidationError,
    validate_purchase,
)

TODAY = date(2025, 6, 1)


def field_of(*args):
    with pytest.raises(PurchaseValidationError) as exc:
        validate_purchase(*args, today=TODAY)
    return exc.value.field


def test_validate_ok_with_comma_and_spaces():
    assert validate_purchase(" Elkjøp ", "1 299,50", "2025-06-01", today=TODAY) == (
        "Elkjøp",
        1299.5,
        "2025-06-01",
    )


def test_validate_store_name():
    assert field_of("   ", 10, "2025-01-01") == "store_name"


@pytest.mark.parametrize("bad", [0, -5, "abc", "", float("nan"), float("inf"), "nan", None])
def test_validate_price(bad):
    assert field_of("X", bad, "2025-01-01") == "price"


@pytest.mark.parametrize("bad", ["2025-02-30", "yesterday", "2025-06-02", ""])
def test_validate_date(bad):
    assert field_of("X", 10, bad) == "purchased_on"


def test_add_all_get_for_item(tmp_path):
    store = PurchaseStore(tmp_path / "p.json")
    assert store.all() == []
    rec = store.add("i1", "TV", "Power Norge", "4 999,00", "2025-01-02")
    store.add("i2", "Kaffe", "På hjørnet", 59, "2025-01-03")
    assert rec.currency == "NOK" and rec.receipt is None and rec.price == 4999.0
    assert len(store.all()) == 2
    assert store.get(rec.id) == rec
    assert [r.id for r in store.for_item("i1")] == [rec.id]


def test_update_and_remove(tmp_path):
    store = PurchaseStore(tmp_path / "p.json")
    rec = store.add("i1", "TV", "Elkjøp", 100, "2025-01-02")
    new = store.update(rec.id, price="90,5", store_name="Komplett")
    assert new.price == 90.5 and new.store_name == "Komplett"
    assert store.get(rec.id).store_name == "Komplett"
    with pytest.raises(PurchaseValidationError):
        store.update(rec.id, price=0)
    assert store.get(rec.id).price == 90.5
    assert store.remove(rec.id).id == rec.id
    assert store.all() == []


def test_corrupt_file_is_left_alone(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{not json", encoding="utf-8")
    store = PurchaseStore(path)
    with pytest.raises(PurchaseFileError):
        store.all()
    with pytest.raises(PurchaseFileError):
        store.add("i1", "TV", "X", 1, "2025-01-01")
    assert path.read_text(encoding="utf-8") == "{not json"
