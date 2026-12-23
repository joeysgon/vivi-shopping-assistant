"""Property test: receipt files never leave the receipt folder."""

import json
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from shopping_agent.config import Settings
from shopping_agent.receipt_store import STORED_NAME, ReceiptStore
from shopping_agent.web.app import create_app

PDF = b"%PDF-1.4\n% fake pdf body\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"fake png body"
SECRET = b"TOP SECRET CANARY"
HEX32 = "0123456789abcdef" * 2

NASTY_NAMES = [
    "..", "../..", "../../etc/passwd", "..\\..\\windows\\system32", "/etc/passwd",
    "C:\\Windows\\x", "C:/Windows/x.pdf", "a/../../b.pdf", "x\x00y.pdf", "a\nb\r.pdf",
    "\u202egpj.pdf", "a" * 1000, "\u00e5" * 1000, "", " . ", "/", "\\",
]
NAMES = st.one_of(
    st.sampled_from(NASTY_NAMES),
    st.text(max_size=1000),
    st.text(alphabet=st.sampled_from(list("./\\:ab \x00\x07\n\u202e\u00f8")), max_size=300),
    st.text(min_size=900, max_size=1000, alphabet=st.sampled_from(["a", "/", ".", "\u00f8"])),
)

BAD_STORED = [
    "../secret.txt", "../../etc/passwd", "/tmp/x.pdf", "a" * 32 + ".exe", "../" + HEX32 + ".pdf",
    HEX32 + ".pdf\n", HEX32 + ".PDF", HEX32 + ".pdf/", "./" + HEX32 + ".pdf", "..\\secret.txt",
    HEX32 + "/../../secret.txt", "", ".", "..", HEX32[:31] + ".pdf", "x" * 400,
]
STORED_NAMES = st.one_of(
    st.sampled_from(BAD_STORED),
    st.text(max_size=100),
    st.text(alphabet=st.sampled_from(list("./\\0a")), max_size=60),
    st.builds(lambda p, e: p + e, st.sampled_from(["../", "..\\", "/", "../../"]), st.text(max_size=40)),
)


def _setup(tmp: Path):
    data_dir = tmp / "data"
    cfg = Settings(aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json")
    app = create_app(cfg, data_dir=data_dir)
    state = app.state.app
    item = state.wishlist.add(name="P", link="https://x.example/p", budget=10.0, priority="Medium")
    rid = state.purchases.add(item.id, "P", "Shop", 5, "2026-01-01").id
    canaries = {
        tmp / "secret.txt": SECRET,
        data_dir / "canary.txt": SECRET,
        data_dir / f"{HEX32}.pdf": SECRET,  # reachable as ../<hex>.pdf
    }
    for path, body in canaries.items():
        path.write_bytes(body)
    return TestClient(app), state, data_dir, data_dir / "receipts", rid, canaries


def _assert_canaries(canaries):
    for path, body in canaries.items():
        assert path.read_bytes() == body, f"canary changed or deleted: {path}"


def _inside(folder: Path):
    folder = folder.resolve()
    for p in folder.iterdir():
        assert p.resolve().parent == folder


@settings(max_examples=150, deadline=None)
@given(name=NAMES, data=st.sampled_from([PDF, PNG]))
def test_uploaded_file_name_never_escapes(name, data):
    # Feature: receipt-vault, Property 4: Files stay inside the receipt folder
    # **Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**
    with tempfile.TemporaryDirectory() as t:
        client, state, data_dir, receipts, rid, canaries = _setup(Path(t))
        r = client.put(
            f"/api/purchases/{rid}/receipt",
            content=data,
            headers={"X-Receipt-Filename": quote(name, safe="")},
        )
        assert r.status_code == 201
        shown = r.json()["receipt"]["original_name"]
        assert "/" not in shown and "\\" not in shown
        assert not any(unicodedata.category(c) == "Cc" for c in shown)
        assert 0 < len(shown) <= 200

        stored = state.purchases.get(rid).receipt.stored_name
        assert STORED_NAME.fullmatch(stored)
        saved = receipts / stored
        assert saved.is_file() and saved.resolve().parent == receipts.resolve()
        assert [p.name for p in receipts.iterdir()] == [stored]  # no stray files
        assert client.get(f"/api/purchases/{rid}/receipt").content == data
        _assert_canaries(canaries)
        assert {p.name for p in Path(t).iterdir()} == {"data", "secret.txt"}


@settings(max_examples=150, deadline=None)
@given(stored=STORED_NAMES)
def test_hand_written_stored_name_is_never_followed(stored):
    # Feature: receipt-vault, Property 4: Files stay inside the receipt folder
    # **Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**
    with tempfile.TemporaryDirectory() as t:
        client, state, data_dir, receipts, rid, canaries = _setup(Path(t))
        receipts.mkdir(parents=True, exist_ok=True)
        pfile = data_dir / "purchases.json"
        doc = json.loads(pfile.read_text(encoding="utf-8"))
        doc["purchases"][0]["receipt"] = {
            "stored_name": stored, "original_name": "r.pdf", "content_type": "application/pdf",
            "size": 3, "uploaded_at": "2026-01-01 10:00",
        }
        pfile.write_text(json.dumps(doc), encoding="utf-8")
        valid = bool(STORED_NAME.fullmatch(stored))

        r = client.get(f"/api/purchases/{rid}/receipt")
        assert SECRET not in r.content
        if not valid:
            assert r.status_code == 404 and r.json()["error"]["code"] == "receipt_missing"
        listed = client.get("/api/purchases").json()["records"][0]["receipt"]
        assert listed["available"] is False and "stored_name" not in json.dumps(listed)

        # A later valid upload replaces the bad record and must not delete anything outside.
        assert client.put(
            f"/api/purchases/{rid}/receipt", content=PDF, headers={"X-Receipt-Filename": "n.pdf"}
        ).status_code == 200
        _assert_canaries(canaries)
        new = state.purchases.get(rid).receipt.stored_name
        assert STORED_NAME.fullmatch(new) and [p.name for p in receipts.iterdir()] == [new]

        # Put the bad name back and delete: the canaries must survive.
        doc = json.loads(pfile.read_text(encoding="utf-8"))
        doc["purchases"][0]["receipt"]["stored_name"] = stored
        pfile.write_text(json.dumps(doc), encoding="utf-8")
        client.delete(f"/api/purchases/{rid}/receipt")
        _assert_canaries(canaries)
        client.delete(f"/api/purchases/{rid}")
        _assert_canaries(canaries)


@settings(max_examples=200, deadline=None)
@given(name=st.one_of(STORED_NAMES, NAMES))
def test_store_methods_never_resolve_outside_folder(name):
    # Feature: receipt-vault, Property 4: Files stay inside the receipt folder
    # **Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        folder = tmp / "data" / "receipts"
        store = ReceiptStore(folder)
        store.save(PDF, "pdf")
        canary = tmp / "secret.txt"
        canary.write_bytes(SECRET)
        (tmp / "data" / "canary.txt").write_bytes(SECRET)

        try:
            p = store.path(name)
        except ValueError:
            p = None
        if p is not None:
            assert STORED_NAME.fullmatch(name)
            assert p.parent == folder.resolve()
        assert isinstance(store.exists(name), bool)
        try:
            store.delete(name)
        except ValueError:
            pass
        assert canary.read_bytes() == SECRET
        assert (tmp / "data" / "canary.txt").read_bytes() == SECRET
        assert {x.name for x in (tmp / "data").iterdir()} == {"receipts", "canary.txt"}


def test_symlink_pointing_outside_is_refused(tmp_path):
    folder = tmp_path / "data" / "receipts"
    folder.mkdir(parents=True)
    secret = tmp_path / "secret.txt"
    secret.write_bytes(SECRET)
    link = folder / f"{HEX32}.pdf"
    try:
        link.symlink_to(secret)
    except OSError:
        pytest.skip("symlinks not available")
    store = ReceiptStore(folder)
    with pytest.raises(ValueError):
        store.path(link.name)
    assert store.exists(link.name) is False
    with pytest.raises(ValueError):
        store.delete(link.name)
    assert secret.read_bytes() == SECRET
