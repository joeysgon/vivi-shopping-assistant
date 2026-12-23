"""Property test: the receipt size limit (1 MB in these tests)."""

import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from shopping_agent.config import Settings
from shopping_agent.web.app import create_app

LIMIT = 1024 * 1024
SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PADDED = SIGNATURE + b"0" * (2 * LIMIT + 1)  # one buffer, sliced per example


def _content(n: int) -> bytes:
    if n >= 8:
        return _PADDED[:n]
    return SIGNATURE[:n]  # empty or a truncated signature


lengths = st.one_of(
    st.sampled_from([0, 1, 7, 8, 9, 100, LIMIT - 1, LIMIT, LIMIT + 1]),
    st.integers(min_value=0, max_value=64),
    st.integers(min_value=LIMIT + 1, max_value=2 * LIMIT),
)


def _snapshot(data_dir: Path):
    receipts = data_dir / "receipts"
    files = (
        {p.name: p.read_bytes() for p in receipts.iterdir()} if receipts.exists() else {}
    )
    return files, (data_dir / "purchases.json").read_bytes()


# Feature: receipt-vault, Property 2: Size limit
# **Validates: Requirements 2.1, 2.2**
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(n=lengths)
def test_size_limit(n):
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        app = create_app(
            Settings(
                aws_region="eu-central-1",
                model_id="m",
                wishlist_path=data_dir / "wishlist.json",
                receipt_max_mb=1,
            ),
            data_dir=data_dir,
        )
        state = app.state.app
        item = state.wishlist.add(
            name="P", link="https://x.example/p", budget=10.0, priority="Medium"
        )
        rid = state.purchases.add(item.id, "P", "Shop", 5, "2026-01-01").id
        before = _snapshot(data_dir)

        r = TestClient(app).put(
            f"/api/purchases/{rid}/receipt",
            content=_content(n),
            headers={"X-Receipt-Filename": quote("r.png")},
        )

        valid = n >= 8
        if n == 0:
            assert r.status_code == 422 and r.json()["error"]["code"] == "receipt_empty"
        elif n > LIMIT:
            assert r.status_code == 413 and r.json()["error"]["code"] == "receipt_too_large"
        elif not valid:
            assert r.status_code == 415
        else:
            assert r.status_code == 201
            assert r.json()["receipt"]["size"] == n

        if r.status_code != 201:
            assert _snapshot(data_dir) == before
