"""Property test: one receipt per purchase, safely replaced and deleted."""

import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from shopping_agent.config import Settings
from shopping_agent.receipt_store import detect_type
from shopping_agent.web.app import create_app

PREFIXES = {
    "pdf": b"%PDF-1.4\n",
    "jpg": b"\xff\xd8\xff\xe0",
    "png": b"\x89PNG\r\n\x1a\n",
    "webp": b"RIFF\x10\x00\x00\x00WEBP",
}
LIMIT = 1024 * 1024  # receipt_max_mb=1
TOO_LARGE = PREFIXES["pdf"] + b"0" * (LIMIT + 1 - len(PREFIXES["pdf"]))
STABLE_FIELDS = (
    "id", "item_id", "product_name", "store_name", "price", "purchased_on",
    "created_at", "product_link", "option_index",
)

valid_upload = st.tuples(
    st.just("valid"), st.sampled_from(sorted(PREFIXES)), st.binary(max_size=200)
)
invalid_upload = st.one_of(
    st.tuples(
        st.just("bad_type"),
        st.binary(min_size=1, max_size=100).filter(lambda b: detect_type(b[:16]) is None),
    ),
    st.tuples(st.just("empty")),
    st.tuples(st.just("too_large")),
)
operation = st.one_of(valid_upload, invalid_upload, st.tuples(st.just("delete")), st.tuples(st.just("get")))


def _files(folder: Path):
    return sorted(folder.iterdir()) if folder.exists() else []


# Feature: receipt-vault, Property 5: One receipt, safely replaced and deleted
# **Validates: Requirements 5.1, 5.3, 5.4**
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(ops=st.lists(operation, min_size=1, max_size=10))
def test_receipt_replace_and_delete_sequences(ops):
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        cfg = Settings(
            aws_region="eu-central-1", model_id="m",
            wishlist_path=data_dir / "wishlist.json", receipt_max_mb=1,
        )
        app = create_app(cfg, data_dir=data_dir)
        client = TestClient(app)
        state = app.state.app
        receipts_dir = data_dir / "receipts"

        item = state.wishlist.add(
            name="Printer", link="https://x.example/p", budget=1000.0, priority="Medium"
        )
        rid = state.purchases.add(item.id, "Printer", "Shop", 500, "2026-01-01").id
        baseline = state.purchases.get(rid).model_dump()

        content = None  # model: bytes of the current receipt, or None
        name = None  # model: original_name of the current receipt

        for step, op in enumerate(ops):
            before = state.purchases.get(rid).model_dump()
            before_files = {p.name: p.read_bytes() for p in _files(receipts_dir)}
            kind = op[0]

            if kind in ("valid", "bad_type", "empty", "too_large"):
                if kind == "valid":
                    data = PREFIXES[op[1]] + op[2]
                    new_name = f"r{step}.{op[1]}"
                elif kind == "bad_type":
                    data, new_name = op[1], f"x{step}.png"
                elif kind == "empty":
                    data, new_name = b"", f"e{step}.pdf"
                else:
                    data, new_name = TOO_LARGE, f"big{step}.pdf"
                r = client.put(
                    f"/api/purchases/{rid}/receipt",
                    content=data,
                    headers={"X-Receipt-Filename": quote(new_name)},
                )
                if kind == "valid":
                    assert r.status_code == (200 if content is not None else 201)
                    content, name = data, new_name
                else:
                    assert r.status_code == {"bad_type": 415, "empty": 422, "too_large": 413}[kind]
                    # a failed upload changes nothing at all
                    assert state.purchases.get(rid).model_dump() == before
                    assert {p.name: p.read_bytes() for p in _files(receipts_dir)} == before_files
            elif kind == "delete":
                r = client.delete(f"/api/purchases/{rid}/receipt")
                if content is None:
                    assert r.status_code == 404
                    assert r.json()["error"]["code"] == "receipt_not_found"
                    assert state.purchases.get(rid).model_dump() == before
                    assert {p.name: p.read_bytes() for p in _files(receipts_dir)} == before_files
                else:
                    assert r.status_code == 200 and r.json()["receipt"] is None
                    content = name = None
            else:  # get
                r = client.get(f"/api/purchases/{rid}/receipt")
                if content is None:
                    assert r.status_code == 404
                else:
                    assert r.status_code == 200 and r.content == content
                assert state.purchases.get(rid).model_dump() == before

            # Invariants after every step
            records = [x for x in state.purchases.all() if x.item_id == item.id]
            assert len(records) == 1
            record = records[0]
            files = _files(receipts_dir)
            if content is None:
                assert record.receipt is None
                assert files == []
            else:
                assert record.receipt is not None
                assert record.receipt.original_name == name
                assert len(files) == 1
                assert files[0].name == record.receipt.stored_name
                assert files[0].read_bytes() == content
            current = record.model_dump()
            for field in STABLE_FIELDS:
                assert current[field] == baseline[field]
