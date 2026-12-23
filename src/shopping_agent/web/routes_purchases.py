"""Home summary, watch list and purchase routes.

Nothing here buys or orders anything: a purchase is only a record of what the
user already bought (Req 9.8). Nothing here starts research either.
"""

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel

from shopping_agent import summary, texts
from shopping_agent.purchase_store import PurchaseValidationError, public_record, validate_purchase
from shopping_agent.report import effective_price, format_price
from shopping_agent.verdict import is_stale
from shopping_agent.web.app import get_state
from shopping_agent.web.errors import error_response
from shopping_agent.wishlist_store import ItemNotFoundError

router = APIRouter()

_FIELD_TEXT_KEYS = {
    "store_name": "ERR_PURCHASE_STORE",
    "price": "ERR_PURCHASE_PRICE",
    "purchased_on": "ERR_PURCHASE_DATE",
}


class PurchaseBody(BaseModel):
    """Fields of a purchase. Wrong or missing values are reported by validate_purchase."""

    store_name: Any = None
    price: Any = None
    purchased_on: Any = None
    option_index: Any = None  # which researched option was bought (checked in the route)


def _find_option(report, index):
    """Return the visible option at `index` of a saved report, or None."""
    if report is None or isinstance(index, bool) or not isinstance(index, int):
        return None
    options = report.result.options
    if not 0 <= index < len(options):
        return None
    # hidden_options is added by another task: read it safely.
    if index in getattr(report, "hidden_options", []):
        return None
    return options[index]


def _option_error():
    return error_response(422, "invalid_option", texts.ERR_OPTION_NOT_FOUND)


def _field_error(exc: PurchaseValidationError):
    key = _FIELD_TEXT_KEYS.get(exc.field)
    message = getattr(texts, key) if key else exc.message
    return error_response(422, "invalid_request", texts.INVALID_REQUEST, {exc.field: message})


def _item_not_found():
    return error_response(404, "not_found", texts.PURCHASE_ITEM_NOT_FOUND)


def _record_not_found():
    return error_response(404, "not_found", texts.PURCHASE_RECORD_NOT_FOUND)


def _add_display(record: dict, receipts) -> dict:
    """Add price_display and swap the stored receipt info for the public one (no stored_name)."""
    record["price_display"] = format_price(record["price"], record.get("currency", "NOK"))
    info = record.get("receipt")
    if info is not None:
        record["receipt"] = {
            "original_name": info["original_name"],
            "content_type": info["content_type"],
            "size": info["size"],
            "uploaded_at": info["uploaded_at"],
            "available": receipts.exists(info["stored_name"]),
        }
    return record


@router.get("/api/home")
def get_home(request: Request):
    state = get_state(request)
    items = state.wishlist.load()
    currency_of = {item.id: item.currency for item in items}
    data = summary.home_summary(
        items, state.reports.all(), state.purchases.all(), datetime.now()
    )
    for entry in data["worth_a_look"]:
        currency = currency_of.get(entry["item_id"], "NOK")
        entry["price_display"] = format_price(entry["price"], currency)
    for entry in data["planning"]:
        entry["best_price_display"] = (
            None
            if entry["best_price"] is None
            else format_price(entry["best_price"], entry["currency"])
        )
        entry["budget_display"] = format_price(entry["budget"], entry["currency"])
    purchased = data["purchased"]
    for record in purchased["recent"]:
        _add_display(record, state.receipts)
    purchased["year_total_display"] = format_price(
        purchased["year_total"], purchased.get("currency", "NOK")
    )
    data["language"] = texts.get_language()
    return data


@router.get("/api/watch")
def get_watch(request: Request):
    state = get_state(request)
    reports = state.reports.all()
    now = datetime.now()
    rows = []
    for item in state.wishlist.load():
        report = reports.get(item.id)
        rows.append(
            {
                "id": item.id,
                "name": item.name,
                "status": item.status,
                "last_report_at": report.created_at if report else None,
                "stale": bool(report and is_stale(report.created_at, now)),
            }
        )
    return {"items": rows, "message_key": "watch_message"}


@router.get("/api/wishlist/{item_id}/purchase-defaults")
def purchase_defaults(item_id: str, request: Request, option_index: int | None = None):
    state = get_state(request)
    try:
        state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _item_not_found()
    result = {"store_name": "", "price": None, "purchased_on": date.today().isoformat()}
    report = state.reports.get(item_id)
    if option_index is not None:
        # A chosen option: use its own store and confirmed price.
        chosen = _find_option(report, option_index)
        if chosen is None:
            return _option_error()
        result["store_name"] = chosen.store_name
        result["price"] = effective_price(chosen)
        return result
    if report is not None:
        best = None
        # Hidden options are skipped.
        for option in [o for i, o in enumerate(report.result.options) if i not in report.hidden_options]:
            price = effective_price(option)
            if price is not None and (best is None or price < best[0]):
                best = (price, option)
        if best is not None:
            result["store_name"] = best[1].store_name
            result["price"] = best[0]
    return result


@router.post("/api/wishlist/{item_id}/purchase", status_code=201)
def create_purchase(item_id: str, body: PurchaseBody, request: Request):
    state = get_state(request)
    try:
        item = state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _item_not_found()
    if item.status == "purchased":
        return error_response(409, "already_purchased", texts.PURCHASE_ALREADY_DONE)
    # Check order: item 404, already purchased 409, option, then the other fields.
    product_name, product_link, option_index = item.name, None, None
    if body.option_index is not None:
        index = body.option_index
        if isinstance(index, bool) or not isinstance(index, int):
            return error_response(
                422, "invalid_request", texts.INVALID_REQUEST,
                {"option_index": texts.ERR_OPTION_NOT_FOUND},
            )
        chosen = _find_option(state.reports.get(item.id), index)
        if chosen is None:
            return _option_error()
        product_name, option_index = chosen.name, index
        link = chosen.store_link or ""
        # Only keep links that are safe to open in the browser.
        product_link = link if link.startswith(("http://", "https://")) else None
    try:
        store, price, day = validate_purchase(body.store_name, body.price, body.purchased_on)
    except PurchaseValidationError as exc:
        return _field_error(exc)
    record = state.purchases.add(
        item.id, product_name, store, price, day,
        product_link=product_link, option_index=option_index,
    )
    state.wishlist.set_status(item.id, "purchased")
    return public_record(record, state.receipts)


@router.get("/api/purchases")
def list_purchases(request: Request, q: str = "", store: str = ""):
    state = get_state(request)
    data = summary.purchases_view(state.purchases.all(), search=q, store=store)
    for record in data["records"]:
        _add_display(record, state.receipts)
    data["totals_display"] = {
        year: format_price(total, "NOK") for year, total in data["totals_by_year"].items()
    }
    return data


@router.put("/api/purchases/{record_id}")
def edit_purchase(record_id: str, body: PurchaseBody, request: Request):
    state = get_state(request)
    if state.purchases.get(record_id) is None:
        return _record_not_found()
    changes = {name: getattr(body, name) for name in body.model_fields_set}
    try:
        record = state.purchases.update(record_id, **changes)
    except PurchaseValidationError as exc:
        return _field_error(exc)
    except KeyError:
        return _record_not_found()
    return public_record(record, state.receipts)


@router.delete("/api/purchases/{record_id}")
def delete_purchase(record_id: str, request: Request):
    state = get_state(request)
    try:
        record = state.purchases.remove(record_id)
    except KeyError:
        return _record_not_found()
    try:
        state.wishlist.set_status(record.item_id, "active")
    except ItemNotFoundError:
        pass  # the item was removed from the wishlist: only the record is deleted
    if record.receipt is not None:  # the receipt file goes with the purchase
        try:
            state.receipts.delete(record.receipt.stored_name)
        except (OSError, ValueError):
            pass
    return {"deleted": record_id}
