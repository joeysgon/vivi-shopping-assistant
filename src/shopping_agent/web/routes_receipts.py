"""Receipt routes: add or replace, view or download, and delete a purchase's receipt.

The browser sends the file as the raw request body. What the file really is
is decided only by its first bytes, never by its name or Content-Type.
"""

from datetime import datetime
from urllib.parse import quote, unquote

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from shopping_agent import texts
from shopping_agent.purchase_store import ReceiptInfo, clean_filename, public_record
from shopping_agent.receipt_store import ALLOWED, detect_type
from shopping_agent.web.app import get_state
from shopping_agent.web.errors import error_response

router = APIRouter()

# Strict rules for pictures: no scripts, nothing loaded from elsewhere.
IMAGE_CSP = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"


def _record_not_found():
    return error_response(404, "not_found", texts.PURCHASE_RECORD_NOT_FOUND)


def _no_receipt():
    return error_response(404, "receipt_not_found", texts.RECEIPT_NOT_FOUND)


def _ascii_fallback(name: str) -> str:
    """A plain-ASCII version of the name for old browsers."""
    return "".join(c if c.isascii() and c.isprintable() and c not in '"\\' else "_" for c in name)


def _disposition(kind: str, name: str) -> str:
    """Content-Disposition with both the ASCII fallback and the real (UTF-8) name."""
    return f"{kind}; filename=\"{_ascii_fallback(name)}\"; filename*=UTF-8''{quote(name, safe='')}"


@router.put("/api/purchases/{record_id}/receipt")
async def put_receipt(record_id: str, request: Request):
    state = get_state(request)
    if state.purchases.get(record_id) is None:
        return _record_not_found()

    # Read the body piece by piece and stop as soon as it is too big.
    limit = state.settings.receipt_max_mb * 1024 * 1024
    chunks, total = [], 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            message = texts.RECEIPT_TOO_LARGE.format(mb=state.settings.receipt_max_mb)
            return error_response(413, "receipt_too_large", message)
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        return error_response(422, "receipt_empty", texts.RECEIPT_EMPTY)
    kind = detect_type(data[:16])
    if kind is None:
        return error_response(415, "receipt_bad_type", texts.RECEIPT_BAD_TYPE)

    raw_name = request.headers.get("x-receipt-filename")
    original = clean_filename(unquote(raw_name) if raw_name else None, kind)
    info_args = dict(
        original_name=original,
        content_type=ALLOWED[kind],
        size=len(data),
        uploaded_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )

    # File first, then the record. If the record cannot be saved, remove the new file again.
    stored = state.receipts.save(data, kind)
    try:
        record, old = state.purchases.set_receipt(
            record_id, ReceiptInfo(stored_name=stored, **info_args)
        )
    except BaseException:
        state.receipts.delete(stored)
        raise
    if old is not None:
        try:
            state.receipts.delete(old.stored_name)
        except (OSError, ValueError):
            pass  # an unused old file is not worth failing the upload
    return JSONResponse(
        public_record(record, state.receipts), status_code=200 if old else 201
    )


@router.get("/api/purchases/{record_id}/receipt")
def get_receipt(record_id: str, request: Request, download: int = 0):
    state = get_state(request)
    record = state.purchases.get(record_id)
    if record is None:
        return _record_not_found()
    info = record.receipt
    if info is None:
        return _no_receipt()
    try:
        path = state.receipts.path(info.stored_name)
    except ValueError:
        path = None
    if path is None or not path.is_file():
        return error_response(404, "receipt_missing", texts.RECEIPT_MISSING)

    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Disposition": _disposition(
            "attachment" if download else "inline", info.original_name
        ),
    }
    if info.content_type.startswith("image/"):
        headers["Content-Security-Policy"] = IMAGE_CSP
    # filename=None: we send our own Content-Disposition above.
    return FileResponse(path, media_type=info.content_type, headers=headers, filename=None)


@router.delete("/api/purchases/{record_id}/receipt")
def delete_receipt(record_id: str, request: Request):
    state = get_state(request)
    record = state.purchases.get(record_id)
    if record is None:
        return _record_not_found()
    if record.receipt is None:
        return _no_receipt()
    try:
        record, old = state.purchases.clear_receipt(record_id)
    except KeyError:
        return _record_not_found()
    if old is not None:
        try:
            state.receipts.delete(old.stored_name)
        except (OSError, ValueError):
            pass  # the record is already cleared; a leftover file is harmless
    return public_record(record, state.receipts)
