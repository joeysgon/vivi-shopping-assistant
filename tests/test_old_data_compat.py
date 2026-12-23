"""Old data files and old API calls keep working (vivi-ui-update, Req 5.6, 5.11, 6.7, 6.9, 7.5, 8.2, 8.3).

"Old format" means: a report without `hidden_options` and a purchase without
`product_link` and `option_index`. Temporary folders only, never `data/`.
"""

import json
import os
import tempfile
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.models import WishlistItem
from shopping_agent.purchase_store import PurchaseStore
from shopping_agent.report_store import ReportStore
from shopping_agent.web.app import create_app
from shopping_agent.web.jobs import ResearchJobs

from shopping_agent.models import Option, ResearchResult


def make_result(name="Thing") -> ResearchResult:
    option = Option(
        name=name, is_original=True, price=100.0, store_name="Shop",
        store_link="https://shop.example/x", price_checked_at="2026-01-01 10:00",
        stock_status=None, delivery_info=None, pros=[], cons=[],
        why_consider=None, better_value=None, price_confirmed=True,
    )
    return ResearchResult(options=[option], shortfall_note=None,
                          recommended_index=0, recommendation="Buy it.")

# ---- helpers: write OLD-format files -----------------------------------

ACTIVE_ID = "item-active"
BOUGHT_ID = "item-bought"
RECORD_ID = "rec-1"
CREATED = "2026-01-01 10:00"


def _settings(data_dir: Path) -> Settings:
    return Settings(aws_region="eu-central-1", model_id="m",
                    wishlist_path=data_dir / "wishlist.json")


def _item_dict(item_id, name, status):
    return {"id": item_id, "name": name, "link": "https://shop.example/" + item_id,
            "budget": 5000.0, "currency": "NOK", "requirements": "", "priority": "Medium",
            "timeline": "no rush", "status": status, "created_at": "2026-01-01T10:00:00+01:00"}


def _option_dict(name, is_original, price, link, confirmed):
    return {"name": name, "is_original": is_original, "price": price, "currency": "NOK",
            "store_name": f"{name} Store", "store_link": link,
            "price_checked_at": CREATED if price is not None else None,
            "stock_status": None, "delivery_info": None, "pros": ["a"], "cons": ["b"],
            "why_consider": None if is_original else "cheap",
            "better_value": None if is_original else True, "price_confirmed": confirmed}


def _report_dict(item_id, options, recommended_index):
    """A saved report exactly as old versions wrote it: no `hidden_options`."""
    return {"item_id": item_id, "created_at": CREATED, "language": "en", "cut_short": False,
            "result": {"options": options, "shortfall_note": None,
                       "recommended_index": recommended_index, "recommendation": "Buy it."}}


def _purchase_dict(item_id, product_name):
    """A purchase exactly as old versions wrote it: no `product_link`, no `option_index`."""
    return {"id": RECORD_ID, "item_id": item_id, "product_name": product_name,
            "store_name": "Old Shop", "price": 4000.0, "currency": "NOK",
            "purchased_on": "2025-01-02", "receipt": None, "created_at": "2025-01-02 10:00"}


def write_old_files(data_dir: Path, options, recommended_index=0) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    items = [_item_dict(ACTIVE_ID, "Active thing", "active"),
             _item_dict(BOUGHT_ID, "Bought thing", "purchased")]
    reports = {ACTIVE_ID: _report_dict(ACTIVE_ID, options, recommended_index),
               BOUGHT_ID: _report_dict(BOUGHT_ID, options, recommended_index)}
    (data_dir / "wishlist.json").write_text(
        json.dumps({"version": 1, "items": items}), encoding="utf-8")
    (data_dir / "reports.json").write_text(
        json.dumps({"version": 1, "reports": reports}), encoding="utf-8")
    (data_dir / "purchases.json").write_text(
        json.dumps({"version": 1, "purchases": [_purchase_dict(BOUGHT_ID, "Bought thing")]}),
        encoding="utf-8")


def _snapshot(data_dir: Path) -> dict:
    """Bytes and mtimes of the three data files."""
    out = {}
    for name in ("wishlist.json", "reports.json", "purchases.json"):
        p = data_dir / name
        out[name] = (p.read_bytes(), os.stat(p).st_mtime_ns)
    return out


# ---- Property 4 ---------------------------------------------------------

link_st = st.one_of(
    st.just(""),
    st.just("javascript:alert(1)"),
    st.just("ftp://x.example/f"),
    st.builds(lambda n: f"https://shop.example/p{n}", st.integers(0, 999)),
    st.builds(lambda n: f"http://shop.example/p{n}", st.integers(0, 999)),
)

alt_option_st = st.builds(
    lambda n, price, link, confirmed: (n, price, link, confirmed),
    st.integers(0, 99),
    st.one_of(st.none(), st.floats(min_value=1, max_value=100000, allow_nan=False)),
    link_st,
    st.sampled_from([True, False, None]),
)


@st.composite
def old_options_st(draw):
    orig_price = draw(st.one_of(st.none(), st.floats(min_value=1, max_value=100000, allow_nan=False)))
    orig_link = draw(link_st)
    options = [_option_dict("Orig", True, orig_price, orig_link, draw(st.sampled_from([True, None])))]
    for i, (n, price, link, confirmed) in enumerate(draw(st.lists(alt_option_st, max_size=3))):
        options.append(_option_dict(f"Alt{i}-{n}", False, price, link, confirmed))
    recommended = draw(st.integers(0, len(options) - 1))
    return options, recommended


# Feature: vivi-ui-update, Property 4: Old data still reads
# Validates: Requirements 5.11, 6.9, 7.5, 8.3
@settings(max_examples=100, deadline=None)
@given(old_options_st())
def test_property_old_data_still_reads(case):
    options, recommended = case
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        write_old_files(data_dir, options, recommended)

        # The stores load the old files with the defaults.
        reports = ReportStore(data_dir / "reports.json").all()
        assert set(reports) == {ACTIVE_ID, BOUGHT_ID}
        assert all(r.hidden_options == [] for r in reports.values())
        records = PurchaseStore(data_dir / "purchases.json").all()
        assert len(records) == 1
        assert records[0].product_link is None and records[0].option_index is None

        client = TestClient(create_app(_settings(data_dir), data_dir=data_dir))

        # Detail of the active item: every option is visible, nothing hidden.
        r = client.get(f"/api/wishlist/{ACTIVE_ID}")
        assert r.status_code == 200
        detail = r.json()
        assert detail["purchase"] is None
        assert detail["report"]["hidden_count"] == 0
        assert detail["report"]["recommendation_hidden"] is False
        assert [o["index"] for o in detail["report"]["options"]] == list(range(len(options)))
        for block, raw in zip(detail["report"]["options"], options):
            assert block["name"] == raw["name"]
            expected_link = raw["store_link"] if raw["store_link"].startswith(("http://", "https://")) else None
            assert block["store_link"] == expected_link
            assert block["is_purchased"] is False

        # Detail of the purchased item: the old record marks the ORIGINAL option.
        r = client.get(f"/api/wishlist/{BOUGHT_ID}")
        assert r.status_code == 200
        bought = r.json()
        assert bought["purchase"]["product_name"] == "Bought thing"
        assert bought["purchase"]["product_link"] is None
        assert bought["purchase"]["option_index"] is None
        assert bought["purchase"]["price_display"]
        flags = [o["is_purchased"] for o in bought["report"]["options"]]
        assert flags == [i == 0 for i in range(len(options))]

        # List answer.
        r = client.get("/api/wishlist")
        assert r.status_code == 200
        by_id = {i["id"]: i for i in r.json()["items"]}
        assert set(by_id) == {ACTIVE_ID, BOUGHT_ID}
        assert by_id[ACTIVE_ID]["purchase"] is None
        assert by_id[BOUGHT_ID]["purchase"]["product_link"] is None

        # Purchases, Home and Watch.
        r = client.get("/api/purchases")
        assert r.status_code == 200
        recs = r.json()["records"]
        assert [x["id"] for x in recs] == [RECORD_ID]
        assert recs[0]["product_link"] is None and recs[0]["option_index"] is None
        assert recs[0]["product_name"] == "Bought thing"

        r = client.get("/api/home")
        assert r.status_code == 200
        recent = r.json()["purchased"]["recent"]
        assert [x["id"] for x in recent] == [RECORD_ID]
        assert recent[0]["product_link"] is None

        r = client.get("/api/watch")
        assert r.status_code == 200
        assert {x["id"] for x in r.json()["items"]} == {ACTIVE_ID, BOUGHT_ID}


# ---- Example tests ------------------------------------------------------

STANDARD_OPTIONS = [
    _option_dict("Orig", True, 4500.0, "https://shop.example/orig", True),
    _option_dict("Alt", False, 3900.0, "https://shop.example/alt", True),
]


def _client(tmp_path, options=None, recommended=1):
    data_dir = tmp_path / "data"
    write_old_files(data_dir, options or STANDARD_OPTIONS, recommended)
    app = create_app(_settings(data_dir), data_dir=data_dir)
    return TestClient(app), app, data_dir


ITEM_FIELDS = set(WishlistItem.model_fields)
LIST_FIELDS = ITEM_FIELDS | {"verdict", "best_price", "price_display", "stale",
                             "report_created_at"}
DETAIL_FIELDS = LIST_FIELDS | {"report", "price_strip"}
REPORT_FIELDS = {"created_at", "language", "language_differs", "stale", "age_days", "cut_short",
                 "shortfall_note", "recommendation", "recommended_index", "options"}
OPTION_FIELDS = {"index", "name", "is_original", "price_display", "price_label", "budget_fit",
                 "store_name", "store_link", "pros", "cons", "why_consider", "better_value",
                 "stock_status", "delivery_info", "is_recommended"}
PURCHASE_FIELDS = {"id", "item_id", "product_name", "store_name", "price", "currency",
                   "purchased_on", "receipt", "created_at", "price_display"}


def test_old_calls_still_work(tmp_path):
    client, app, _ = _client(tmp_path)

    # Existing answer fields are all still present (extra fields are allowed).
    detail = client.get(f"/api/wishlist/{ACTIVE_ID}").json()
    assert DETAIL_FIELDS <= set(detail)
    assert REPORT_FIELDS <= set(detail["report"])
    assert all(OPTION_FIELDS <= set(o) for o in detail["report"]["options"])
    assert LIST_FIELDS <= set(client.get("/api/wishlist").json()["items"][0])

    # Old purchase-defaults call, no parameter.
    r = client.get(f"/api/wishlist/{ACTIVE_ID}/purchase-defaults")
    assert r.status_code == 200
    assert r.json() == {"store_name": "Alt Store", "price": 3900.0,
                        "purchased_on": date.today().isoformat()}

    # Old purchase call, no option_index: names the wishlist item as before.
    body = {"store_name": "Shop", "price": 3900, "purchased_on": date.today().isoformat()}
    r = client.post(f"/api/wishlist/{ACTIVE_ID}/purchase", json=body)
    assert r.status_code == 201
    record = r.json()
    assert PURCHASE_FIELDS <= set(record)
    assert record["product_name"] == "Active thing"
    assert record["product_link"] is None and record["option_index"] is None
    assert app.state.app.wishlist.get_by_id(ACTIVE_ID).status == "purchased"

    # The new answer still carries the old fields, and the purchase is shown.
    detail = client.get(f"/api/wishlist/{ACTIVE_ID}").json()
    assert DETAIL_FIELDS <= set(detail)
    assert detail["purchase"]["id"] == record["id"]
    assert [o["is_purchased"] for o in detail["report"]["options"]] == [True, False]


def test_new_research_clears_hidden_options(tmp_path):
    """Req 6.7: the new report replaces the old one, so nothing stays hidden."""
    data_dir = tmp_path / "data"
    options = STANDARD_OPTIONS + [_option_dict("Alt2", False, 3000.0, "https://s.example/2", True)]
    write_old_files(data_dir, options, 1)
    app = create_app(_settings(data_dir), data_dir=data_dir)
    client = TestClient(app)
    state = app.state.app

    assert client.post(f"/api/wishlist/{ACTIVE_ID}/options/2/hide").status_code == 200
    assert state.reports.get(ACTIVE_ID).hidden_options == [2]

    jobs = ResearchJobs(state.settings, state.reports, agent_factory=lambda: object(),
                        research_fn=lambda item, agent: (make_result("Fresh"), []))
    app.state.jobs = jobs
    assert client.post(f"/api/wishlist/{ACTIVE_ID}/research").status_code == 202
    jobs.wait(5)
    assert client.get("/api/research/status").json()["state"] == "done"

    saved = state.reports.get(ACTIVE_ID)
    assert saved.hidden_options == []
    assert saved.result.options[0].name == "Fresh"
    detail = client.get(f"/api/wishlist/{ACTIVE_ID}").json()
    assert detail["report"]["hidden_count"] == 0
    assert [o["name"] for o in detail["report"]["options"]] == ["Fresh"]


def test_viewing_pages_does_not_rewrite_data_files(tmp_path):
    data_dir = tmp_path / "data"
    write_old_files(data_dir, STANDARD_OPTIONS, 1)
    before = _snapshot(data_dir)

    # Starting the app does not rewrite the files.
    app = create_app(_settings(data_dir), data_dir=data_dir)
    assert _snapshot(data_dir) == before

    client = TestClient(app)
    for url in ("/api/home", "/api/wishlist", f"/api/wishlist/{ACTIVE_ID}",
                f"/api/wishlist/{BOUGHT_ID}", "/api/purchases", "/api/watch",
                f"/api/wishlist/{ACTIVE_ID}/purchase-defaults"):
        assert client.get(url).status_code == 200, url
    assert _snapshot(data_dir) == before
