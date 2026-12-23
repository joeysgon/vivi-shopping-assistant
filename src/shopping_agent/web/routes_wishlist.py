"""Wishlist routes: list, add, read (with saved report), edit and delete items."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel

from shopping_agent import texts, ui_texts, validation
from shopping_agent.purchase_store import public_record
from shopping_agent.report import budget_fit, effective_price, format_price
from shopping_agent.summary import sort_items
from shopping_agent.verdict import compute_verdict, is_stale, report_age_days
from shopping_agent.web.app import get_state
from shopping_agent.web.errors import error_response
from shopping_agent.wishlist_store import ItemNotFoundError

router = APIRouter()

# Field name -> (validator, texts key of the error message).
_VALIDATORS = {
    "name": (validation.validate_name, "ERR_NAME"),
    "link": (validation.validate_link, "ERR_LINK"),
    "budget": (validation.validate_budget, "ERR_BUDGET"),
    "priority": (validation.validate_priority, "ERR_PRIORITY"),
    "timeline": (validation.validate_timeline, "ERR_TIMELINE"),
}


class ItemBody(BaseModel):
    """Loose body: values are checked by our own validators, not by pydantic."""

    name: Any = None
    link: Any = None
    budget: Any = None
    requirements: Any = None
    priority: Any = None
    timeline: Any = None


def _text(value: Any) -> str:
    """Turn a JSON value (text, number or null) into the text a user would type."""
    return "" if value is None else str(value)


def _validate(values: dict) -> tuple[dict, dict]:
    """Check every given field. Returns (clean values, {field: message})."""
    clean, errors = {}, {}
    for key, value in values.items():
        if key == "requirements":
            clean[key] = _text(value).strip()
            continue
        validator, error_key = _VALIDATORS[key]
        try:
            clean[key] = validator(_text(value))
        except ValueError:
            errors[key] = getattr(texts, error_key)  # message in the current language
    return clean, errors


def _invalid(errors: dict):
    return error_response(422, "invalid_fields", texts.INVALID_REQUEST, errors)


def _not_found():
    message = ui_texts.get_ui_texts(texts.get_language())["item_not_found"]
    return error_response(404, "not_found", message)


def _verdict_block(item, report, now) -> dict:
    """Verdict info plus the best price, as plain JSON values."""
    info = compute_verdict(report, item.budget)
    return {
        "verdict": info.verdict,
        "icon": info.icon,
        "reason_key": info.reason_key,
        "reason_values": dict(info.reason_values),
        "progress": info.progress,
        "best_price": info.best_price,
        "price_display": format_price(info.best_price, item.currency)
        if info.best_price is not None
        else None,
    }


def _latest_purchase(state, item) -> dict | None:
    """The newest purchase record of an item (with price_display), or None."""
    records = state.purchases.for_item(item.id)
    if not records:
        return None
    latest = max(records, key=lambda r: r.created_at)  # newest by created_at
    return public_record(latest, state.receipts)  # no stored file name


def _item_json(item, report, now, purchase=None) -> dict:
    """One item as shown in lists. `purchase` is the latest purchase or None."""
    block = _verdict_block(item, report, now)
    return {
        **item.model_dump(),
        "verdict": {k: block[k] for k in ("verdict", "icon", "reason_key", "reason_values", "progress")},
        "best_price": block["best_price"],
        "price_display": block["price_display"],
        "stale": bool(report and is_stale(report.created_at, now)),
        "report_created_at": report.created_at if report else None,
        "purchase": purchase,
    }


def _is_purchased(index, option, purchase) -> bool:
    """True when the latest purchase is this option (old records mark the original)."""
    if purchase is None:
        return False
    if purchase.get("option_index") is None:
        return bool(option.is_original)
    return purchase["option_index"] == index


def _option_block(index, option, item, recommended_index, purchase=None) -> dict:
    """One option card. Only a confirmed price is shown, with its label."""
    price = effective_price(option)
    link = option.store_link or ""
    safe_link = link if link.startswith(("http://", "https://")) else None
    if price is not None:
        price_label = {"kind": "checked", "at": option.price_checked_at}
    else:
        price_label = {"kind": "not_confirmed"}
    return {
        "index": index,
        "name": option.name,
        "is_original": option.is_original,
        "price_display": format_price(price, option.currency) if price is not None else None,
        "price_label": price_label,
        "budget_fit": budget_fit(price, item.budget),
        "store_name": option.store_name,
        "store_link": safe_link,
        "pros": option.pros,
        "cons": option.cons,
        "why_consider": option.why_consider,
        "better_value": option.better_value,
        "stock_status": option.stock_status,
        "delivery_info": option.delivery_info,
        "is_recommended": index == recommended_index,
        "is_purchased": _is_purchased(index, option, purchase),
    }


def _report_block(item, report, now, purchase=None) -> dict | None:
    """The saved report as JSON, or None when the item was never researched."""
    if report is None:
        return None
    result = report.result
    hidden = set(report.hidden_options)
    return {
        "created_at": report.created_at,
        "language": report.language,
        "language_differs": report.language != texts.get_language(),
        "stale": is_stale(report.created_at, now),
        "age_days": report_age_days(report.created_at, now),
        "cut_short": report.cut_short,
        "shortfall_note": result.shortfall_note,
        "recommendation": result.recommendation,
        "recommended_index": result.recommended_index,
        # Hidden options are left out; the others keep their original index.
        "options": [
            _option_block(i, option, item, result.recommended_index, purchase)
            for i, option in enumerate(result.options)
            if i not in hidden
        ],
        "hidden_count": len([i for i in hidden if 0 <= i < len(result.options)]),
        "recommendation_hidden": result.recommended_index in hidden,
    }


def _detail_json(item, report, now, purchase=None) -> dict:
    """Item + report block + verdict + price strip + latest purchase."""
    block = _verdict_block(item, report, now)
    return {
        **_item_json(item, report, now, purchase),
        "report": _report_block(item, report, now, purchase),
        "price_strip": {
            "best_price": block["best_price"],
            "price_display": block["price_display"],
            "budget": item.budget,
            "progress": block["progress"],
        },
    }


@router.get("/api/wishlist")
def list_wishlist(request: Request, sort: str = "priority"):
    if sort not in ("priority", "created"):
        return error_response(400, "bad_sort", texts.INVALID_REQUEST, {"sort": "priority|created"})
    state = get_state(request)
    items = sort_items(state.wishlist.load(), sort)
    reports = state.reports.all()
    now = datetime.now()
    return {
        "items": [
            _item_json(
                i, reports.get(i.id), now,
                _latest_purchase(state, i) if i.status == "purchased" else None,
            )
            for i in items
        ]
    }


@router.post("/api/wishlist", status_code=201)
def add_item(body: ItemBody, request: Request):
    # Defaults match the terminal: Medium priority, no rush.
    values = {
        "name": body.name,
        "link": body.link,
        "budget": body.budget,
        "requirements": body.requirements,
        "priority": body.priority if _text(body.priority).strip() else "Medium",
        "timeline": body.timeline if _text(body.timeline).strip() else "no rush",
    }
    clean, errors = _validate(values)
    if errors:
        return _invalid(errors)  # nothing is saved
    item = get_state(request).wishlist.add(clean)
    return _item_json(item, None, datetime.now())


@router.get("/api/wishlist/{item_id}")
def get_item(item_id: str, request: Request):
    state = get_state(request)
    try:
        item = state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _not_found()
    return _detail_json(item, state.reports.get(item_id), datetime.now(), _latest_purchase(state, item))


@router.put("/api/wishlist/{item_id}")
def edit_item(item_id: str, body: ItemBody, request: Request):
    state = get_state(request)
    try:
        state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _not_found()
    # Partial update: only the fields that were sent.
    given = {k: getattr(body, k) for k in body.model_fields_set}
    clean, errors = _validate(given)
    if errors:
        return _invalid(errors)  # file unchanged
    item = state.wishlist.update(item_id, **clean) if clean else state.wishlist.get_by_id(item_id)
    return _detail_json(item, state.reports.get(item_id), datetime.now(), _latest_purchase(state, item))


@router.delete("/api/wishlist/{item_id}")
def delete_item(item_id: str, request: Request):
    state = get_state(request)
    try:
        state.wishlist.remove(item_id)
    except ItemNotFoundError:
        return _not_found()
    state.reports.remove(item_id)  # the saved report goes too
    return {"ok": True}


@router.post("/api/wishlist/{item_id}/options/show-all")
def show_all_options(item_id: str, request: Request):
    state = get_state(request)
    try:
        state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _not_found()
    report = state.reports.get(item_id)
    if report is not None and report.hidden_options:  # nothing to change otherwise
        state.reports.save(report.model_copy(update={"hidden_options": []}))
    return {"hidden_options": []}


@router.post("/api/wishlist/{item_id}/options/{index}/hide")
def hide_option(item_id: str, index: int, request: Request):
    state = get_state(request)
    try:
        state.wishlist.get_by_id(item_id)
    except ItemNotFoundError:
        return _not_found()
    report = state.reports.get(item_id)
    options = report.result.options if report is not None else []
    if not 0 <= index < len(options):
        return error_response(400, "invalid_option", texts.ERR_OPTION_NOT_FOUND)
    if options[index].is_original:  # the tracked product itself is never hidden
        return error_response(400, "invalid_option", texts.ERR_OPTION_CANNOT_HIDE)
    hidden = sorted(set(report.hidden_options) | {index})
    if hidden != report.hidden_options:
        state.reports.save(report.model_copy(update={"hidden_options": hidden}))
    return {"hidden_options": hidden}
