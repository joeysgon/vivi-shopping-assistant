"""Property test: the receipt type comes from the contents."""

import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from shopping_agent.receipt_store import ALLOWED, ReceiptStore, detect_type

SETTINGS = settings(max_examples=100, deadline=None)

SIGNATURES = {
    "pdf": b"%PDF-",
    "jpg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
}


def reference_kind(data: bytes) -> str | None:
    """Independent check written from the file format rules."""
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if len(data) >= 12 and data[0:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


@st.composite
def signed_content(draw):
    kind = draw(st.sampled_from(["pdf", "jpg", "png", "webp"]))
    tail = draw(st.binary(max_size=64))
    if kind == "webp":
        size = draw(st.binary(min_size=4, max_size=4))
        return kind, b"RIFF" + size + b"WEBP" + tail
    return kind, SIGNATURES[kind] + tail


def _mixed_case(draw, text: bytes) -> bytes:
    flags = draw(st.lists(st.booleans(), min_size=len(text), max_size=len(text)))
    return bytes(
        (c - 32 if flag and 97 <= c <= 122 else c) for c, flag in zip(text, flags)
    )


@st.composite
def non_receipt_content(draw):
    start = draw(
        st.sampled_from(
            [
                b"<!DOCTYPE html>",
                b"<html",
                b"<svg",
                b"<?xml",
                b"#!/bin/sh",
                b"<script",
                b"{",
                b"[1, 2]",
                b"hello world",
                b"\xef\xbb\xbf<html",
            ]
        )
    )
    start = _mixed_case(draw, start)
    spaces = draw(st.binary(max_size=5).map(lambda b: bytes(x % 4 and 32 or 10 for x in b)))
    tail = draw(st.binary(max_size=64))
    return spaces + start + tail


# Feature: receipt-vault, Property 1: The type comes from the contents
# **Validates: Requirements 1.2**
@SETTINGS
@given(st.binary(max_size=64))
def test_detect_type_matches_reference_for_random_bytes(data):
    expected = reference_kind(data)
    assert detect_type(data) == expected
    if expected is not None:
        assert data.startswith(
            {**SIGNATURES, "webp": b"RIFF"}[expected]
        )


# Feature: receipt-vault, Property 1: The type comes from the contents
@SETTINGS
@given(signed_content())
def test_signature_gives_right_kind(case):
    kind, data = case
    assert detect_type(data) == kind


# Feature: receipt-vault, Property 1: The type comes from the contents
@SETTINGS
@given(non_receipt_content())
def test_html_script_text_is_refused(data):
    assert detect_type(data) is None


# Feature: receipt-vault, Property 1: The type comes from the contents
@SETTINGS
@given(
    st.sampled_from(sorted(ALLOWED)),
    st.binary(max_size=256),
)
def test_save_stores_kind_extension_and_exact_bytes(kind, data):
    with tempfile.TemporaryDirectory() as tmp:
        store = ReceiptStore(Path(tmp))
        name = store.save(data, kind)
        assert name.endswith("." + kind)
        stored = store.path(name)
        assert stored.suffix == "." + kind
        assert stored.read_bytes() == data
        assert [p.name for p in Path(tmp).iterdir()] == [name]
