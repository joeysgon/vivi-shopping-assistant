"""Numbers and lists for the home screen, wishlist and purchases. Pure functions.

Nothing here reads files or uses the network. The caller passes in the data.
"""

from datetime import date, datetime

from shopping_agent.report import effective_price
from shopping_agent.verdict import compute_verdict, is_stale, visible_options

# Lower number = shown first.
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def sort_items(items, by="priority"):
    """Return a new sorted list. The input list is not changed."""
    # Newest first. sorted() is stable, so equal dates keep their old order.
    newest_first = sorted(items, key=lambda item: item.created_at, reverse=True)
    if by == "created":
        return newest_first
    # Second, stable pass by priority: equal priorities stay newest first.
    return sorted(newest_first, key=lambda item: PRIORITY_ORDER.get(item.priority, 99))


def _active(items):
    """Only the items we still want to buy."""
    return [item for item in items if item.status == "active"]


def planning_items(items, reports, now: datetime, limit=3):
    """The first `limit` active items (priority, then newest) with their verdict."""
    result = []
    for item in sort_items(_active(items), "priority")[:limit]:
        report = reports.get(item.id)
        info = compute_verdict(report, item.budget)
        result.append(
            {
                "id": item.id,
                "name": item.name,
                "budget": item.budget,
                "currency": item.currency,
                "priority": item.priority,
                "verdict": {
                    "verdict": info.verdict,
                    "icon": info.icon,
                    "reason_key": info.reason_key,
                    "reason_values": dict(info.reason_values),
                    "progress": info.progress,
                },
                "best_price": info.best_price,
                "stale": bool(report and is_stale(report.created_at, now)),
                "report_created_at": report.created_at if report else None,
            }
        )
    return result


def worth_a_look(items, reports):
    """Active items that have a confirmed price at or under the budget."""
    entries = []
    for item in _active(items):
        report = reports.get(item.id)
        if report is None:
            continue
        # Find the lowest confirmed price that fits the budget.
        best = None  # (price, option_index, option)
        for index, option in visible_options(report):  # hidden ones are skipped
            price = effective_price(option)
            if price is not None and price <= item.budget:
                if best is None or price < best[0]:
                    best = (price, index, option)
        if best is None:
            continue
        price, index, option = best
        discount = max(0.0, 1 - price / item.budget) if item.budget > 0 else 0.0
        entries.append(
            {
                "item_id": item.id,
                "name": item.name,
                "priority": item.priority,
                "budget": item.budget,
                "option_index": index,
                "option_name": option.name,
                "store_name": option.store_name,
                "store_link": option.store_link,
                "price": price,
                "discount": discount,
                "discount_percent": round(discount * 100),
                "report_created_at": report.created_at,
            }
        )
    # High priority first, then bigger discount, then name so the order is steady.
    entries.sort(key=lambda e: (PRIORITY_ORDER.get(e["priority"], 99), -e["discount"], e["name"]))
    return entries


def _newest_first(purchases):
    """Purchases sorted by purchase date, then by when they were saved."""
    return sorted(purchases, key=lambda p: (p.purchased_on, p.created_at), reverse=True)


def purchased_summary(purchases, today: date, limit=3):
    """Latest purchases and the total spent in the current year."""
    year = today.year
    year_total = sum(p.price for p in purchases if p.purchased_on[:4] == str(year))
    return {
        "recent": [p.model_dump() for p in _newest_first(purchases)[:limit]],
        "year": year,
        "year_total": year_total,
        "currency": "NOK",
    }


def home_summary(items, reports, purchases, now: datetime):
    """Everything the home screen needs."""
    return {
        "worth_a_look": worth_a_look(items, reports),
        "planning": planning_items(items, reports, now),
        "purchased": purchased_summary(purchases, now.date()),
        "has_items": len(items) > 0,
    }


def purchases_view(purchases, search="", store=""):
    """Filtered purchases (newest first), totals per year and all store names."""
    text = (search or "").strip().lower()
    store_name = (store or "").strip().lower()
    chosen = [
        p
        for p in purchases
        if (not text or text in p.product_name.lower())
        and (not store_name or p.store_name.lower() == store_name)
    ]
    chosen = _newest_first(chosen)
    totals: dict[str, float] = {}
    for p in chosen:
        year = p.purchased_on[:4]
        totals[year] = totals.get(year, 0.0) + p.price
    return {
        "records": [p.model_dump() for p in chosen],
        "totals_by_year": totals,
        "stores": sorted({p.store_name for p in purchases}),
    }
