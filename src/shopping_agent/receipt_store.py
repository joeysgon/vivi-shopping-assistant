"""Saves receipt files (PDF or pictures) in one folder, safely.

The uploaded file name is never used on disk. Every file gets a new random name.
"""

import os
import re
import tempfile
import uuid
from pathlib import Path

# The file types we accept, and the exact type we send back to the browser
ALLOWED = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}

# The only shape a stored name can have: 32 hex characters plus an allowed extension
STORED_NAME = re.compile(r"^[0-9a-f]{32}\.(pdf|jpg|png|webp)$")


def detect_type(head: bytes) -> str | None:
    """Look at the first bytes of a file ("magic numbers") and return its real type, or None."""
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


class ReceiptStore:
    """A folder of receipt files. It only ever touches files inside that folder."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def save(self, data: bytes, kind: str) -> str:
        """Save the bytes under a new random name and return that name."""
        if kind not in ALLOWED:
            raise ValueError(f"Unsupported receipt type: {kind!r}")
        self.folder.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}.{kind}"
        # Write to a temp file first, then rename, so a half-written file never has the real name
        fd, tmp_name = tempfile.mkstemp(dir=self.folder, prefix="upload-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp_name, self.folder / stored_name)
        except BaseException:
            # Clean up the temp file if anything went wrong
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass
            raise
        return stored_name

    def path(self, stored_name: str) -> Path:
        """Return the full path of a stored file. Refuses any name we did not generate."""
        if not isinstance(stored_name, str) or not STORED_NAME.fullmatch(stored_name):
            raise ValueError("Invalid receipt file name")
        folder = self.folder.resolve()
        full = (self.folder / stored_name).resolve()
        if full.parent != folder:
            raise ValueError("Receipt path is outside the receipt folder")
        return full

    def exists(self, stored_name: str) -> bool:
        """True when the file is there. An invalid name gives False, not an error."""
        try:
            return self.path(stored_name).is_file()
        except ValueError:
            return False

    def delete(self, stored_name: str) -> None:
        """Delete a stored file. A missing file is fine; an invalid name raises ValueError."""
        try:
            self.path(stored_name).unlink()
        except FileNotFoundError:
            pass
