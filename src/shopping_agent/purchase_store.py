"""Saved purchases ("I bought this") kept in a small JSON file."""

import math
import uuid
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from shopping_agent.jsonio import JsonFileError, read_json, write_json


class PurchaseFileError(Exception):
    """The purchases file is damaged. It is left untouched."""


class PurchaseValidationError(ValueError):
    """A purchase field is not valid. `.field` says which one."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.message = message


class PurchaseRecord(BaseModel):
    id: str
    item_id: str
    product_name: str
    store_name: str
    price: float
    currency: str = "NOK"
    purchased_on: str  # YYYY-MM-DD
    receipt: str | None = None  # reserved for later, stays None
    # Which researched option was bought. Old files have neither: they load as None.
    product_link: str | None = None
    option_index: int | None = None
    created_at: str  # YYYY-MM-DD HH:MM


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
        records = self._load()
        for i, rec in enumerate(records):
            if rec.id == record_id:
                del records[i]
                self._save(records)
                return rec
        raise KeyError(record_id)
