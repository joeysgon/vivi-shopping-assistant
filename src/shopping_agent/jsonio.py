"""Tiny helpers to read and write JSON files safely."""

import json
import os
import tempfile
from pathlib import Path


class JsonFileError(Exception):
    """The file exists but does not contain valid JSON."""


def read_json(path: Path, default):
    """Read a JSON file. A missing file gives `default`; bad JSON raises JsonFileError."""
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise JsonFileError(f"Cannot read {path.name}: {exc}") from exc


def write_json(path: Path, data) -> None:
    """Write JSON safely: write a temp file in the same folder, then replace the real file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_name, path)
    except BaseException:
        # Clean up the temp file if anything went wrong
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
