"""Old purchases without receipts keep working, and the other receipt routes (receipt-vault).

Temporary folders only, never `data/`.
"""

import json
import os
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

from shopping_agent.config import Settings
from shopping_agent.purchase_store import PurchaseStore
from shopping_agent.web.app import create_app
from shopping_agent.web.chat import build_context

PDF = b"%PDF-1.4\n% fake pdf body\n%%EOF"


def _make_app(data_dir: Path):
    s = Settings(aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json")
    return create_app(s, data_dir=data_dir)


# ---- Property 6 ---------------------------------------------------------

STORE_NAMES = st.text(
    alphabet=st.sampled_from(list("abcdeklmnoprstuvABCKLMN0123456789 -&æøåÆØÅéü")),
    min_size=1, max_size=30,
).filter(lambda s: s.strip() != "")

old_record_st = st.fixed_dictionaries({
    "store": STORE_NAMES,
    "price": st.floats(min_value=0.01, max_value=1_000_000, allow_nan=False, allow_infinity=False),
    "day": st.dates(min_value=date(2000, 1, 1), max_value=date(2026, 1, 1)),
    "key_style": st.sampled_from(["null", "absent"]),
})


# Feature: receipt-vault, Property 6: Old purchases still work
# **Validates: Requirements 6.1, 6.2, 6.3**
@settings(max_examples=100, deadline=None)
@given(st.lists(old_record_st, min_size=1, max_size=3))
def test_property_old_purchases_without_receipt_still_work(cases):
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        app = _make_app(data_dir)
        state = app.state.app
        item = state.wishlist.add(name="Old thing", link="https://x.example/p", budget=500.0,
                                  priority="Medium")
        records = []
        for n, c in enumerate(cases):
            rec = {"id": f"rec-{n}", "item_id": item.id, "product_name": "Old thing",
                   "store_name": c["store"], "price": c["price"], "currency": "NOK",
                   "purchased_on": c["day"].isoformat(), "created_at": f"2025-01-0{n + 1} 10:00"}
            if c["key_style"] == "null":
                rec["receipt"] = None
            records.append(rec)
        pfile = data_dir / "purchases.json"
        pfile.write_text(json.dumps({"version": 1, "purchases": records}, ensure_ascii=False),
                         encoding="utf-8")
        before = (pfile.read_bytes(), os.stat(pfile).st_mtime_ns)

        loaded = PurchaseStore(pfile).all()
        assert len(loaded) == len(cases)
        assert all(r.receipt is None for r in loaded)

        client = TestClient(app)
        r = client.get("/api/purchases")
        assert r.status_code == 200
        listed = r.json()["records"]
        assert {x["id"] for x in listed} == {x["id"] for x in records}
        assert all(x["receipt"] is None for x in listed)
        assert {x["store_name"] for x in listed} == {c["store"] for c in cases}

        r = client.get("/api/home")
        assert r.status_code == 200
        recent = r.json()["purchased"]["recent"]
        assert recent and all(x["receipt"] is None for x in recent)

        assert client.get("/api/wishlist").status_code == 200
        r = client.get(f"/api/wishlist/{item.id}")
        assert r.status_code == 200
        assert r.json()["purchase"]["receipt"] is None

        assert (pfile.read_bytes(), os.stat(pfile).st_mtime_ns) == before
        assert not (data_dir / "receipts").exists()


# ---- Example tests (only what test_web_receipts_examples.py does not cover) ----


@pytest.fixture
def app_and_dir(tmp_path):
    data_dir = tmp_path / "data"
    return _make_app(data_dir), data_dir


@pytest.fixture
def client(app_and_dir):
    return TestClient(app_and_dir[0])


@pytest.fixture
def purchase(app_and_dir, client):
    state = app_and_dir[0].state.app
    item = state.wishlist.add(name="Printer", link="https://x.example/p", budget=1000.0,
                              priority="Medium")
    body = {"store_name": "Shop", "price": 500, "purchased_on": "2026-01-01"}
    record = client.post(f"/api/wishlist/{item.id}/purchase", json=body).json()
    return item.id, record["id"]


def _put(client, rid, data, name="Kvittering ø.pdf", **kwargs):
    headers = {"X-Receipt-Filename": quote(name), **kwargs.pop("headers", {})}
    return client.put(f"/api/purchases/{rid}/receipt", content=data, headers=headers, **kwargs)


def _files(folder):
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


@pytest.mark.parametrize(
    "data,name,ctype",
    [
        (b"<!DOCTYPE html><html><body><script>alert(1)</script></body></html>",
         "photo.png", "image/png"),
        (b"<svg onload=alert(1) xmlns='http://www.w3.org/2000/svg'></svg>", "x.jpg", "image/jpeg"),
    ],
)
def test_renamed_html_and_svg_are_refused(client, app_and_dir, purchase, data, name, ctype):
    _, rid = purchase
    r = _put(client, rid, data, name=name, headers={"Content-Type": ctype})
    assert r.status_code == 415 and r.json()["error"]["code"] == "receipt_bad_type"
    assert _files(app_and_dir[1] / "receipts") == []
    assert client.get("/api/purchases").json()["records"][0]["receipt"] is None


def test_foreign_origin_is_403_on_get_and_delete(client, app_and_dir, purchase):
    _, rid = purchase
    assert _put(client, rid, PDF).status_code == 201
    evil = {"Origin": "http://evil.example"}
    assert client.get(f"/api/purchases/{rid}/receipt", headers=evil).status_code == 403
    assert client.delete(f"/api/purchases/{rid}/receipt", headers=evil).status_code == 403
    # Nothing was deleted by the refused call.
    assert len(_files(app_and_dir[1] / "receipts")) == 1
    assert client.get(f"/api/purchases/{rid}/receipt").status_code == 200


def test_missing_file_then_new_upload_works(client, app_and_dir, purchase):
    _, rid = purchase
    receipts = app_and_dir[1] / "receipts"
    assert _put(client, rid, PDF).status_code == 201
    for p in receipts.iterdir():
        p.unlink()
    r = client.get(f"/api/purchases/{rid}/receipt")
    assert r.status_code == 404 and r.json()["error"]["code"] == "receipt_missing"
    assert client.get("/api/purchases").json()["records"][0]["receipt"]["available"] is False

    r = _put(client, rid, PDF)
    assert r.status_code == 200  # a receipt record already existed, so this is a replacement
    assert r.json()["receipt"]["available"] is True
    assert len(_files(receipts)) == 1
    assert client.get(f"/api/purchases/{rid}/receipt").content == PDF


def test_chat_context_has_no_receipt_data(app_and_dir, client, purchase):
    state = app_and_dir[0].state.app
    _, rid = purchase
    assert _put(client, rid, PDF, name="SecretKvittering123.pdf").status_code == 201
    record = state.purchases.get(rid)
    assert record.receipt is not None

    text = build_context(state.wishlist.load(), state.reports.all(), state.purchases.all(), None)
    assert "Shop" in text  # the purchase itself is still listed
    assert record.receipt.stored_name not in text
    assert "stored_name" not in text
    assert "SecretKvittering123" not in text
    assert "receipt" not in text.lower()
