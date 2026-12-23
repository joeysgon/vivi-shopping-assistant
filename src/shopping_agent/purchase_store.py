"""Saved purchases ("I bought this") kept in a small JSON file."""

import math
import threading
import unicodedata
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ValidationError

from shopping_agent.jsonio import JsonFileError, read_json, write_json
from shopping_agent.report import format_price

if TYPE_CHECKING:
    from shopping_agent.receipt_store import ReceiptStore

# Two web requests can arrive at the same time. This lock makes them take turns
# when they read, change and write purchases.json.
_LOCK = threading.Lock()


class PurchaseFileError(Exception):
    """The purchases file is damaged. It is left untouched."""


class PurchaseValidationError(ValueError):
    """A purchase field is not valid. `.field` says which one."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.message = message


class ReceiptInfo(BaseModel):
    """The receipt file that belongs to one purchase."""

    stored_name: str  # name inside data/receipts/, never shown to the user
    original_name: str  # cleaned name of the uploaded file
    content_type: str
    size: int  # bytes
    uploaded_at: str  # YYYY-MM-DD HH:MM


class PurchaseRecord(BaseModel):
    id: str
    item_id: str
    product_name: str
    store_name: str
    price: float
    currency: str = "NOK"
    purchased_on: str  # YYYY-MM-DD
    receipt: ReceiptInfo | None = None  # old files have null: they load as None
    # Which researched option was bought. Old files have neither: they load as None.
    product_link: str | None = None
    option_index: int | None = None
    created_at: str  # YYYY-MM-DD HH:MM


def clean_filename(raw: str | None, kind: str) -> str:
    """Make an uploaded file name safe to show: no folders, no hidden characters."""
    name = (raw or "").replace("\\", "/").split("/")[-1]
    # Remove control characters (category Cc) and invisible format characters (Cf).
    name = "".join(c for c in name if unicodedata.category(c) not in ("Cc", "Cf"))
    name = name.strip(" .")[:200].strip(" .")
    return name or f"receipt.{kind}"


def validate_purchase(
    store_name, price, purchased_on, today: date | None = None
) -> tuple[str, float, str]:
    """Check the three user-entered fields. Returns cleaned (store, price, date)."""
    # Store name
    store = store_name.strip() if isinstance(store_name, str) else ""
    if not store:
        raise PurchaseValidationError("store_name", "Please enter the store name.")

    # Price: accept numbers, or text like "1 299,50"
    bad_price = PurchaseValidationError("price", "Price must be a number greater than 0.")
    if isinstance(price, bool):
        raise bad_price
    if isinstance(price, str):
        cleaned = "".join(price.split()).replace("\u00a0", "").replace(",", ".")
        try:
            value = float(cleaned)
        except ValueError:
            raise bad_price from None
    elif isinstance(price, (int, float)):
        value = float(price)
    else:
        raise bad_price
    if not math.isfinite(value) or value <= 0:
        raise bad_price

    # Date: real ISO date, not in the future
    bad_date = PurchaseValidationError(
        "purchased_on", "Enter a real date like 2025-01-31 that is not in the future."
    )
    if not isinstance(purchased_on, str):
        raise bad_date
    try:
        day = date.fromisoformat(purchased_on.strip())
    except ValueError:
        raise bad_date from None
    if day > (today or date.today()):
        raise bad_date
    return store, value, day.isoformat()


class PurchaseStore:
    """Reads and writes data/purchases.json."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def _load(self) -> list[PurchaseRecord]:
        try:
            data = read_json(self.path, {"version": 1, "purchases": []})
        except JsonFileError as exc:
            raise PurchaseFileError(f"The purchases file is damaged: {exc}") from exc
        try:
            return [PurchaseRecord(**p) for p in data["purchases"]]
        except (KeyError, TypeError, ValidationError) as exc:
            raise PurchaseFileError(f"The purchases file has an unexpected format: {exc}") from exc

    def _save(self, records: list[PurchaseRecord]) -> None:
        write_json(
            self.path,
            {"version": 1, "purchases": [r.model_dump() for r in records]},
        )

    def all(self) -> list[PurchaseRecord]:
        return self._load()

    def get(self, record_id: str) -> PurchaseRecord | None:
        return next((r for r in self._load() if r.id == record_id), None)

    def for_item(self, item_id: str) -> list[PurchaseRecord]:
        return [r for r in self._load() if r.item_id == item_id]

    def add(
        self,
        item_id,
        product_name,
        store_name,
        price,
        purchased_on,
        product_link: str | None = None,
        option_index: int | None = None,
    ) -> PurchaseRecord:
        store, value, day = validate_purchase(store_name, price, purchased_on)
        with _LOCK:
            return self._add_locked(
                item_id, product_name, store, value, day, product_link, option_index
            )

    def _add_locked(
        self, item_id, product_name, store, value, day, product_link, option_index
    ) -> PurchaseRecord:
        records = self._load()
        record = PurchaseRecord(
            id=str(uuid.uuid4()),
            item_id=item_id,
            product_name=product_name,
            store_name=store,
            price=value,
            purchased_on=day,
            product_link=product_link,
            option_index=option_index,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        records.append(record)
        self._save(records)
        return record

    def update(self, record_id: str, **fields) -> PurchaseRecord:
        unknown = set(fields) - {"store_name", "price", "purchased_on"}
        if unknown:
            raise ValueError(f"Cannot change: {', '.join(sorted(unknown))}")
        with _LOCK:
            return self._update_locked(record_id, fields)

    def _update_locked(self, record_id: str, fields: dict) -> PurchaseRecord:
        records = self._load()
        for i, rec in enumerate(records):
            if rec.id == record_id:
                store, value, day = validate_purchase(
                    fields.get("store_name", rec.store_name),
                    fields.get("price", rec.price),
                    fields.get("purchased_on", rec.purchased_on),
                )
                records[i] = rec.model_copy(
                    update={"store_name": store, "price": value, "purchased_on": day}
                )
                self._save(records)
                return records[i]
        raise KeyError(record_id)

    def remove(self, record_id: str) -> PurchaseRecord:
        with _LOCK:
            records = self._load()
            for i, rec in enumerate(records):
                if rec.id == record_id:
                    del records[i]
                    self._save(records)
                    return rec
        raise KeyError(record_id)

    def _change_receipt(
        self, record_id: str, info: ReceiptInfo | None
    ) -> tuple[PurchaseRecord, ReceiptInfo | None]:
        """Put `info` (or None) on a purchase. Returns the new record and the old info."""
        with _LOCK:
            records = self._load()  # a damaged file raises here, before anything is written
            for i, rec in enumerate(records):
                if rec.id == record_id:
                    records[i] = rec.model_copy(update={"receipt": info})
                    self._save(records)
                    return records[i], rec.receipt
        raise KeyError(record_id)

    def set_receipt(
        self, record_id: str, info: ReceiptInfo
    ) -> tuple[PurchaseRecord, ReceiptInfo | None]:
        return self._change_receipt(record_id, info)

    def clear_receipt(self, record_id: str) -> tuple[PurchaseRecord, ReceiptInfo | None]:
        return self._change_receipt(record_id, None)


def public_record(record: PurchaseRecord, receipts: "ReceiptStore | None") -> dict:
    """The purchase as sent to the browser: price text added, stored file name hidden."""
    data = record.model_dump()
    data["price_display"] = format_price(record.price, record.currency)
    info = record.receipt
    if info is None:
        data["receipt"] = None
    else:
        data["receipt"] = {
            "original_name": info.original_name,
            "content_type": info.content_type,
            "size": info.size,
            "uploaded_at": info.uploaded_at,
            "available": receipts is not None and receipts.exists(info.stored_name),
        }
    return data
