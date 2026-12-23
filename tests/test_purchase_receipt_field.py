"""Tests for the receipt field on purchases, file name cleaning and the setting."""

import json

import pytest

from shopping_agent.config import load_settings
from shopping_agent.purchase_store import (
    PurchaseFileError,
    PurchaseStore,
    ReceiptInfo,
    clean_filename,
    public_record,
)
from shopping_agent.receipt_store import ReceiptStore

OLD_RECORD = {
    "id": "p1", "item_id": "i1", "product_name": "Chair", "store_name": "Shop",
    "price": 400.0, "currency": "NOK", "purchased_on": "2025-01-02",
    "created_at": "2025-01-02 10:00",
}


def make_info(name="abc.pdf"):
    return ReceiptInfo(
        stored_name=name, original_name="kvittering.pdf", content_type="application/pdf",
        size=12, uploaded_at="2025-01-03 09:00",
    )


def store_with(tmp_path, **extra):
    path = tmp_path / "purchases.json"
    path.write_text(
        json.dumps({"version": 1, "purchases": [{**OLD_RECORD, **extra}]}), encoding="utf-8"
    )
    return PurchaseStore(path)


# --- old files still load ---

def test_old_file_with_null_receipt_loads(tmp_path):
    store = store_with(tmp_path, receipt=None)
    assert store.get("p1").receipt is None


def test_old_file_without_receipt_field_loads(tmp_path):
    store = store_with(tmp_path)
    assert store.get("p1").receipt is None


# --- set_receipt / clear_receipt ---

def test_set_and_clear_receipt_round_trip(tmp_path):
    store = store_with(tmp_path)
    info = make_info()
    record, old = store.set_receipt("p1", info)
    assert old is None and record.receipt == info
    assert store.get("p1").receipt == info

    newer = make_info("def.pdf")
    record, old = store.set_receipt("p1", newer)
    assert old == info and record.receipt == newer

    record, old = store.clear_receipt("p1")
    assert old == newer and record.receipt is None
    assert store.get("p1").receipt is None
    assert store.get("p1").store_name == "Shop"  # other fields unchanged


def test_unknown_id_raises_key_error(tmp_path):
    store = store_with(tmp_path)
    with pytest.raises(KeyError):
        store.set_receipt("nope", make_info())
    with pytest.raises(KeyError):
        store.clear_receipt("nope")


def test_damaged_file_raises_and_is_not_changed(tmp_path):
    path = tmp_path / "purchases.json"
    path.write_text("{ not json", encoding="utf-8")
    store = PurchaseStore(path)
    with pytest.raises(PurchaseFileError):
        store.set_receipt("p1", make_info())
    with pytest.raises(PurchaseFileError):
        store.clear_receipt("p1")
    assert path.read_text(encoding="utf-8") == "{ not json"


# --- clean_filename ---

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("../../.env", "env"),
        ("C:\\Users\\x\\kvittering.pdf", "kvittering.pdf"),
        ("a\nb.pdf", "ab.pdf"),
        ("   ", "receipt.pdf"),
        (None, "receipt.pdf"),
        ("..", "receipt.pdf"),
        ("Kvittering æøå ÆØÅ.pdf", "Kvittering æøå ÆØÅ.pdf"),
        ("a\u202eb.pdf", "ab.pdf"),  # hidden right-to-left mark removed
    ],
)
def test_clean_filename_examples(raw, expected):
    assert clean_filename(raw, "pdf") == expected


def test_clean_filename_cuts_long_names():
    assert len(clean_filename("a" * 300 + ".pdf", "pdf")) == 200


# --- public_record ---

def test_public_record_hides_stored_name_and_sets_available(tmp_path):
    receipts = ReceiptStore(tmp_path / "receipts")
    stored = receipts.save(b"%PDF-1.7\nhi", "pdf")
    store = store_with(tmp_path)
    record, _ = store.set_receipt("p1", make_info(stored))

    data = public_record(record, receipts)
    assert data["price_display"]
    assert data["receipt"] == {
        "original_name": "kvittering.pdf", "content_type": "application/pdf",
        "size": 12, "uploaded_at": "2025-01-03 09:00", "available": True,
    }
    assert stored not in json.dumps(data)

    receipts.delete(stored)
    assert public_record(record, receipts)["receipt"]["available"] is False
    assert public_record(record, None)["receipt"]["available"] is False


def test_public_record_without_receipt(tmp_path):
    store = store_with(tmp_path)
    assert public_record(store.get("p1"), None)["receipt"] is None


# --- setting ---

def test_receipt_max_mb_setting(monkeypatch):
    monkeypatch.delenv("RECEIPT_MAX_MB", raising=False)
    assert load_settings().receipt_max_mb == 10
    for value, expected in [("25", 25), ("abc", 10), ("0", 10)]:
        monkeypatch.setenv("RECEIPT_MAX_MB", value)
        assert load_settings().receipt_max_mb == expected
