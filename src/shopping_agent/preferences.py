"""Saves the user's chosen language in a small JSON file next to the wishlist."""

import json
import os
from pathlib import Path

LANGUAGES = ("en", "no")


def preferences_path(wishlist_path) -> Path:
    """The preferences file lives in the same folder as the wishlist."""
    return Path(wishlist_path).parent / "preferences.json"


def load_language(path) -> str | None:
    """Return the saved language code, or None if missing, broken or unknown."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        code = data.get("language")
    except (OSError, ValueError, AttributeError):
        return None
    return code if code in LANGUAGES else None


def save_language(path, code: str) -> None:
    """Write the language safely: temp file first, then replace the real file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps({"version": 1, "language": code}), encoding="utf-8")
    os.replace(temp, path)
