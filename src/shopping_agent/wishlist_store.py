"""Saves and loads the wishlist in one JSON file.

File format: {"version": 1, "items": [ ... ]}
"""

import json
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from shopping_agent.models import WishlistItem
from shopping_agent.validation import (
    validate_budget,
    validate_link,
    validate_name,
    validate_priority,
    validate_timeline,
)


class WishlistFileError(Exception):
    """The wishlist file exists but cannot be read (bad JSON or wrong shape)."""


class ItemNotFoundError(KeyError):
    """No wishlist item has this id."""

    def __str__(self) -> str:  # KeyError would show extra quotes
        return str(self.args[0]) if self.args else ""


# Fields that update() may change, and the check for each one.
_EDITABLE = {
    "name": validate_name,
    "link": validate_link,
    "budget": validate_budget,
    "requirements": str,
    "priority": validate_priority,
    "timeline": validate_timeline,
}


class WishlistStore:
    """Keeps wishlist items in a JSON file."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> list[WishlistItem]:
        """Read all items. A missing file means an empty wishlist."""
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:  # ValueError covers bad JSON
            raise WishlistFileError(f"Could not read {self.path}: {err}") from err
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise WishlistFileError(
                f'{self.path} must look like {{"version": 1, "items": [...]}}'
            )
        try:
            return [WishlistItem(**entry) for entry in data["items"]]
        except (ValidationError, TypeError) as err:
            raise WishlistFileError(f"Bad item in {self.path}: {err}") from err

    def add(self, item_data: dict | None = None, **fields) -> WishlistItem:
        """Create an item (new id, status active, time now), save it, return it.

        Pass the fields as a dict or as keyword arguments.
        """
        values = {**(item_data or {}), **fields}
        # These three are always set by the store, never by the caller.
        values["id"] = str(uuid.uuid4())
        values["status"] = "active"
        values["created_at"] = datetime.now().astimezone().isoformat()
        item = WishlistItem(**values)
        items = self.load()  # raises WishlistFileError if the file is bad
        items.append(item)
        self._save(items)
        return item

    def get(self, number: int) -> WishlistItem:
        """Return the item with this 1-based number (as shown in the list)."""
        items = self.load()
        if not 1 <= number <= len(items):
            raise IndexError(
                f"No item number {number}. Choose a number from 1 to {len(items)}."
                if items
                else f"No item number {number}. The wishlist is empty."
            )
        return items[number - 1]

    def get_by_id(self, item_id: str) -> WishlistItem:
        """Return the item with this id, or raise ItemNotFoundError."""
        for item in self.load():
            if item.id == item_id:
                return item
        raise ItemNotFoundError(f"No wishlist item with id {item_id!r}.")

    def update(self, item_id: str, **fields) -> WishlistItem:
        """Change some fields of one item and save. Bad values raise ValueError."""
        unknown = set(fields) - set(_EDITABLE)
        if unknown:
            raise ValueError(f"Cannot change: {', '.join(sorted(unknown))}")
        # Check every new value first, so nothing is saved if one is bad.
        clean = {}
        for key, value in fields.items():
            if key == "requirements":
                clean[key] = (value or "").strip()
            else:
                clean[key] = _EDITABLE[key](value if isinstance(value, str) else str(value))
        items = self.load()
        index = self._find(items, item_id)
        items[index] = items[index].model_copy(update=clean)  # id, status, created_at stay
        self._save(items)
        return items[index]

    def remove(self, item_id: str) -> None:
        """Delete one item and save."""
        items = self.load()
        del items[self._find(items, item_id)]
        self._save(items)

    def set_status(self, item_id: str, status: str) -> WishlistItem:
        """Set the status to "active" or "purchased" and save."""
        if status not in ("active", "purchased"):
            raise ValueError('Status must be "active" or "purchased".')
        items = self.load()
        index = self._find(items, item_id)
        items[index] = items[index].model_copy(update={"status": status})
        self._save(items)
        return items[index]

    @staticmethod
    def _find(items: list[WishlistItem], item_id: str) -> int:
        """Position of the item with this id, or raise ItemNotFoundError."""
        for index, item in enumerate(items):
            if item.id == item_id:
                return index
        raise ItemNotFoundError(f"No wishlist item with id {item_id!r}.")

    def _save(self, items: list[WishlistItem]) -> None:
        """Write to a temp file first, then swap it in, so a crash can't corrupt the file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "items": [i.model_dump() for i in items]}
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=self.path.name + ".", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                json.dump(data, tmp, indent=2, ensure_ascii=False)
            os.replace(tmp_name, self.path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            raise
