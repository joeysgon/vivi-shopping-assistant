"""Example tests for the receipt file store."""

from pathlib import Path

import pytest

from shopping_agent.receipt_store import ALLOWED, STORED_NAME, ReceiptStore, detect_type

PDF = b"%PDF-1.7\nhello"
JPG = b"\xff\xd8\xff\xe0data"
PNG = b"\x89PNG\r\n\x1a\nrest"
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 "


@pytest.mark.parametrize(
    "head,kind",
    [(PDF, "pdf"), (JPG, "jpg"), (PNG, "png"), (WEBP, "webp")],
)
def test_detect_type_known_signatures(head, kind):
    assert detect_type(head) == kind


@pytest.mark.parametrize(
    "head",
    [
        b"<!DOCTYPE html><html>",
        b"<svg xmlns='http://www.w3.org/2000/svg'>",
        b"<?xml version='1.0'?>",
        b"#!/bin/sh\necho hi",
        b"<script>alert(1)</script>",
        b"RIFF\x00\x00\x00\x00WAVE",
        b"",
        b"%PD",
    ],
)
def test_detect_type_refuses_other_content(head):
    assert detect_type(head) is None


def test_save_path_exists_delete(tmp_path):
    store = ReceiptStore(tmp_path / "receipts")
    name = store.save(PDF, "pdf")
    assert STORED_NAME.fullmatch(name) and name.endswith(".pdf")
    assert store.exists(name)
    assert store.path(name).read_bytes() == PDF
    store.delete(name)
    assert not store.exists(name)


def test_save_leaves_no_temp_file(tmp_path):
    folder = tmp_path / "receipts"
    store = ReceiptStore(folder)
    name = store.save(PNG, "png")
    assert [p.name for p in folder.iterdir()] == [name]


def test_failed_save_removes_temp_file(tmp_path, monkeypatch):
    folder = tmp_path / "receipts"
    store = ReceiptStore(folder)

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("shopping_agent.receipt_store.os.replace", boom)
    with pytest.raises(OSError):
        store.save(PDF, "pdf")
    assert list(folder.iterdir()) == []


def test_save_refuses_unknown_kind(tmp_path):
    store = ReceiptStore(tmp_path / "receipts")
    with pytest.raises(ValueError):
        store.save(b"x", "html")
    assert not (tmp_path / "receipts").exists()


@pytest.mark.parametrize(
    "bad",
    ["../x.pdf", "/etc/passwd", "ABC.pdf", "a/b.pdf", "a\\b.pdf", "", "x" * 32 + ".pdf"],
)
def test_path_refuses_bad_names(tmp_path, bad):
    store = ReceiptStore(tmp_path / "receipts")
    with pytest.raises(ValueError):
        store.path(bad)
    assert store.exists(bad) is False
    with pytest.raises(ValueError):
        store.delete(bad)


def test_delete_missing_file_is_fine(tmp_path):
    store = ReceiptStore(tmp_path / "receipts")
    store.delete("0" * 32 + ".pdf")


def test_delete_never_touches_outside_files(tmp_path):
    outside = tmp_path / "x.pdf"
    outside.write_bytes(PDF)
    store = ReceiptStore(tmp_path / "receipts")
    with pytest.raises(ValueError):
        store.delete("../x.pdf")
    assert outside.exists()


def test_allowed_types():
    assert set(ALLOWED) == {"pdf", "jpg", "png", "webp"}


def test_gitignore_lists_receipts_folder():
    gitignore = Path(__file__).resolve().parent.parent / ".gitignore"
    assert "data/receipts/" in gitignore.read_text(encoding="utf-8").splitlines()
