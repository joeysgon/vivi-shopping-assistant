"""API tests for the receipt routes (temp data folder, real files)."""

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from shopping_agent import texts
from shopping_agent.config import Settings
from shopping_agent.purchase_store import PurchaseFileError
from shopping_agent.web.app import create_app

PNG = b"\x89PNG\r\n\x1a\n" + b"fake png body"
PDF = b"%PDF-1.4\n% fake pdf body\n%%EOF"
JPG = b"\xff\xd8\xff\xe0" + b"fake jpeg body"
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"fake webp body"


def _make_app(tmp_path, **extra):
    data_dir = tmp_path / "data"
    settings = Settings(
        aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json", **extra
    )
    return create_app(settings, data_dir=data_dir), data_dir


@pytest.fixture
def app_and_dir(tmp_path):
    return _make_app(tmp_path)


@pytest.fixture
def state(app_and_dir):
    return app_and_dir[0].state.app


@pytest.fixture
def client(app_and_dir):
    return TestClient(app_and_dir[0])


@pytest.fixture
def receipts_dir(app_and_dir):
    return app_and_dir[1] / "receipts"


@pytest.fixture
def purchase(client, state):
    """A purchased item with one purchase record. Returns (item id, record id)."""
    item = state.wishlist.add(name="Printer", link="https://x.example/p", budget=1000.0,
                              priority="Medium")
    body = {"store_name": "Shop", "price": 500, "purchased_on": "2026-01-01"}
    record = client.post(f"/api/wishlist/{item.id}/purchase", json=body).json()
    return item.id, record["id"]


def _put(client, record_id, data, name="Kvittering ø.pdf", **kwargs):
    headers = {"X-Receipt-Filename": quote(name), **kwargs.pop("headers", {})}
    return client.put(f"/api/purchases/{record_id}/receipt", content=data, headers=headers, **kwargs)


def _files(folder):
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


@pytest.mark.parametrize(
    "data,content_type",
    [(PDF, "application/pdf"), (PNG, "image/png"), (JPG, "image/jpeg"), (WEBP, "image/webp")],
)
def test_upload_each_allowed_type(client, purchase, receipts_dir, data, content_type):
    _, rid = purchase
    r = _put(client, rid, data, headers={"Content-Type": "text/plain"})  # the header is ignored
    assert r.status_code == 201
    receipt = r.json()["receipt"]
    assert receipt["content_type"] == content_type
    assert receipt["size"] == len(data) and receipt["available"] is True
    assert "stored_name" not in receipt
    assert len(_files(receipts_dir)) == 1


def test_replace_gives_200_and_removes_old_file(client, purchase, receipts_dir):
    _, rid = purchase
    assert _put(client, rid, PDF).status_code == 201
    old_files = _files(receipts_dir)
    r = _put(client, rid, PNG, name="new.png")
    assert r.status_code == 200
    assert r.json()["receipt"]["content_type"] == "image/png"
    new_files = _files(receipts_dir)
    assert len(new_files) == 1 and new_files != old_files


def test_get_inline_and_download_headers(client, purchase):
    _, rid = purchase
    _put(client, rid, PDF)
    r = client.get(f"/api/purchases/{rid}/receipt")
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["cross-origin-resource-policy"] == "same-origin"
    disposition = r.headers["content-disposition"]
    assert disposition.startswith("inline;")
    assert "filename*=UTF-8''" + quote("Kvittering ø.pdf", safe="") in disposition
    assert 'filename="Kvittering _.pdf"' in disposition
    assert "content-security-policy" not in r.headers  # PDFs: none

    d = client.get(f"/api/purchases/{rid}/receipt?download=1")
    assert d.headers["content-disposition"].startswith("attachment;")


def test_csp_only_for_images(client, purchase):
    _, rid = purchase
    _put(client, rid, PNG, name="a.png")
    r = client.get(f"/api/purchases/{rid}/receipt")
    assert r.headers["content-type"] == "image/png"
    assert r.headers["content-security-policy"] == (
        "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    )


def test_delete_receipt_keeps_record(client, purchase, receipts_dir):
    _, rid = purchase
    _put(client, rid, PDF)
    r = client.delete(f"/api/purchases/{rid}/receipt")
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"] is None and body["id"] == rid and body["store_name"] == "Shop"
    assert _files(receipts_dir) == []
    assert client.get(f"/api/purchases/{rid}/receipt").status_code == 404


def test_too_large_is_413(tmp_path):
    app, data_dir = _make_app(tmp_path, receipt_max_mb=1)
    client = TestClient(app)
    state = app.state.app
    item = state.wishlist.add(name="P", link="https://x.example/p", budget=10.0, priority="Medium")
    rid = state.purchases.add(item.id, "P", "Shop", 5, "2026-01-01").id
    big = PDF + b"0" * (1024 * 1024 + 1 - len(PDF))
    r = _put(client, rid, big)
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "receipt_too_large"
    assert r.json()["error"]["message"] == texts.RECEIPT_TOO_LARGE.format(mb=1)
    assert _files(data_dir / "receipts") == []
    ok = PDF + b"0" * (1024 * 1024 - len(PDF))  # exactly the limit is fine
    assert _put(client, rid, ok).status_code == 201


def test_empty_is_422(client, purchase):
    _, rid = purchase
    r = _put(client, rid, b"")
    assert r.status_code == 422 and r.json()["error"]["code"] == "receipt_empty"


@pytest.mark.parametrize(
    "data", [b"<html><script>alert(1)</script></html>", b"<svg xmlns='http://www.w3.org/2000/svg'/>"]
)
def test_wrong_type_is_415(client, purchase, receipts_dir, data):
    _, rid = purchase
    r = _put(client, rid, data, name="fake.png", headers={"Content-Type": "image/png"})
    assert r.status_code == 415 and r.json()["error"]["code"] == "receipt_bad_type"
    assert _files(receipts_dir) == []


def test_404_cases(client, purchase):
    _, rid = purchase
    for call in (
        lambda: _put(client, "nope", PDF),
        lambda: client.get("/api/purchases/nope/receipt"),
        lambda: client.delete("/api/purchases/nope/receipt"),
    ):
        r = call()
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    for r in (client.get(f"/api/purchases/{rid}/receipt"), client.delete(f"/api/purchases/{rid}/receipt")):
        assert r.status_code == 404 and r.json()["error"]["code"] == "receipt_not_found"


def test_missing_file_is_404_receipt_missing(client, purchase, receipts_dir):
    _, rid = purchase
    _put(client, rid, PDF)
    for p in receipts_dir.iterdir():
        p.unlink()
    r = client.get(f"/api/purchases/{rid}/receipt")
    assert r.status_code == 404 and r.json()["error"]["code"] == "receipt_missing"
    listed = client.get("/api/purchases").json()["records"][0]
    assert listed["receipt"]["available"] is False


def test_stored_name_never_in_json(client, state, purchase):
    item_id, rid = purchase
    _put(client, rid, PDF)
    stored = state.purchases.get(rid).receipt.stored_name
    answers = [
        client.get("/api/purchases"),
        client.get("/api/home"),
        client.get(f"/api/wishlist/{item_id}"),
        client.get("/api/wishlist"),
        client.put(f"/api/purchases/{rid}", json={"store_name": "Other"}),
        _put(client, rid, PNG),
    ]
    for r in answers:
        assert r.status_code == 200
        assert stored not in r.text and "stored_name" not in r.text
    assert client.get(f"/api/wishlist/{item_id}").json()["purchase"]["receipt"]["available"] is True


def test_deleting_purchase_deletes_file(client, purchase, receipts_dir):
    _, rid = purchase
    _put(client, rid, PDF)
    assert client.delete(f"/api/purchases/{rid}").status_code == 200
    assert _files(receipts_dir) == []


def test_removing_wishlist_item_keeps_purchase_and_file(client, state, purchase, receipts_dir):
    item_id, rid = purchase
    _put(client, rid, PDF)
    assert client.delete(f"/api/wishlist/{item_id}").status_code == 200
    assert state.purchases.get(rid).receipt is not None
    assert len(_files(receipts_dir)) == 1


def test_failed_record_save_leaves_no_new_file(client, state, purchase, receipts_dir, monkeypatch):
    _, rid = purchase

    def boom(*args, **kwargs):
        raise PurchaseFileError("damaged")

    monkeypatch.setattr(state.purchases, "set_receipt", boom)
    r = _put(client, rid, PDF)
    assert r.status_code == 500 and r.json()["error"]["code"] == "data_file_error"
    assert _files(receipts_dir) == []


def test_foreign_origin_is_403(client, purchase, receipts_dir):
    _, rid = purchase
    r = _put(client, rid, PDF, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert _files(receipts_dir) == []
