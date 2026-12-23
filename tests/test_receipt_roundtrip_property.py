"""Property test: uploading a receipt and downloading it gives back the same file."""

import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from shopping_agent.config import Settings
from shopping_agent.purchase_store import clean_filename
from shopping_agent.receipt_store import ALLOWED
from shopping_agent.web.app import create_app

SIGNATURES = {
    "pdf": b"%PDF-",
    "jpg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
    "webp": b"RIFF\x00\x00\x00\x00WEBP",
}

# Names: any unicode (no lone surrogates), plus tricky pieces, or empty, or no header at all.
_tricky = st.sampled_from(
    ["", " ", "..", "a/b.pdf", "..\\..\\x.png", '"quoted".pdf', "Kvittering æøå ÅØÆ.pdf",
     "tab\there.png", "nul\x00byte", "line\nbreak\r.jpg", "\u202eevil.pdf", "/", "\\"]
)
_free = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300)
names = st.one_of(st.none(), _tricky, _free, st.builds(lambda a, b: a + b, _tricky, _free))


# Feature: receipt-vault, Property 3: Upload and download give back the same file
# **Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    kind=st.sampled_from(sorted(ALLOWED)),
    body=st.binary(min_size=0, max_size=4000),
    name=names,
)
def test_upload_then_download_gives_same_file(kind, body, name):
    content = SIGNATURES[kind] + body
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        cfg = Settings(
            aws_region="eu-central-1", model_id="m", wishlist_path=data_dir / "wishlist.json"
        )
        app = create_app(cfg, data_dir=data_dir)
        client = TestClient(app)
        state = app.state.app
        item = state.wishlist.add(
            name="P", link="https://x.example/p", budget=10.0, priority="Medium"
        )
        rid = state.purchases.add(item.id, "P", "Shop", 5, "2026-01-01").id

        headers = {} if name is None else {"X-Receipt-Filename": quote(name, safe="")}
        expected_name = clean_filename(name or None, kind)

        put = client.put(f"/api/purchases/{rid}/receipt", content=content, headers=headers)
        assert put.status_code == 201
        receipt = put.json()["receipt"]
        assert receipt["original_name"] == expected_name
        assert receipt["content_type"] == ALLOWED[kind]
        assert receipt["size"] == len(content)
        assert receipt["available"] is True
        assert "stored_name" not in receipt

        view = client.get(f"/api/purchases/{rid}/receipt")
        assert view.status_code == 200
        assert view.content == content
        assert view.headers["content-type"].startswith(ALLOWED[kind])
        assert view.headers["x-content-type-options"] == "nosniff"
        assert view.headers["cache-control"] == "no-store"
        assert view.headers["content-disposition"].startswith("inline")

        down = client.get(f"/api/purchases/{rid}/receipt?download=1")
        assert down.status_code == 200
        assert down.content == content
        disposition = down.headers["content-disposition"]
        assert disposition.startswith("attachment")
        marker = "filename*=UTF-8''"
        assert marker in disposition
        assert unquote(disposition.split(marker, 1)[1]) == expected_name

        for response in (view, down):
            if kind == "pdf":
                assert "content-security-policy" not in response.headers
            else:
                assert "content-security-policy" in response.headers
