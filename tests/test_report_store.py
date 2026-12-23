"""Tests for report_store.py: saving, replacing, removing and broken files."""

import re

import pytest

from shopping_agent.models import Option, ResearchResult
from shopping_agent.report_store import ReportFileError, ReportStore, SavedReport, now_string


def make_option(name, confirmed):
    return Option(
        name=name,
        is_original=True,
        price=7670.0,
        store_name="Elkjøp",
        store_link="https://example.com/a",
        price_checked_at="2026-12-20T21:19:00",
        stock_status=None,
        delivery_info=None,
        pros=["Bra bilde"],
        cons=["Dyr"],
        why_consider=None,
        better_value=None,
        price_confirmed=confirmed,
    )


def make_report(item_id="a", text="Anbefalt: kjøp på tilbud, æøå"):
    result = ResearchResult(
        options=[make_option("TV 1", True), make_option("TV 2", False), make_option("TV 3", None)],
        shortfall_note=None,
        recommended_index=0,
        recommendation=text,
    )
    return SavedReport(
        item_id=item_id, created_at="2026-12-20 21:19", language="no", cut_short=False, result=result
    )


def test_now_string_format():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", now_string())


def test_round_trip_keeps_norwegian_and_confirmed_values(tmp_path):
    store = ReportStore(tmp_path / "reports.json")
    report = make_report()
    store.save(report)
    loaded = ReportStore(tmp_path / "reports.json").get("a")
    assert loaded == report
    assert [o.price_confirmed for o in loaded.result.options] == [True, False, None]
    assert "æøå" in (tmp_path / "reports.json").read_text(encoding="utf-8")


def test_save_replaces_old_and_keeps_others(tmp_path):
    store = ReportStore(tmp_path / "reports.json")
    store.save(make_report("a", "old"))
    store.save(make_report("b", "other"))
    store.save(make_report("a", "new"))
    reports = store.all()
    assert set(reports) == {"a", "b"}
    assert reports["a"].result.recommendation == "new"
    assert reports["b"].result.recommendation == "other"


def test_remove(tmp_path):
    store = ReportStore(tmp_path / "reports.json")
    store.save(make_report("a"))
    store.save(make_report("b"))
    store.remove("a")
    store.remove("missing")  # removing an unknown id does nothing
    assert set(store.all()) == {"b"}
    assert store.get("a") is None


def test_missing_file_is_empty(tmp_path):
    store = ReportStore(tmp_path / "nope.json")
    assert store.all() == {}
    assert store.get("a") is None


@pytest.mark.parametrize("content", ["{not json", '{"version": 1}', '{"reports": []}', '{"reports": {"a": {}}}'])
def test_broken_file_raises_and_stays_unchanged(tmp_path, content):
    path = tmp_path / "reports.json"
    path.write_text(content, encoding="utf-8")
    store = ReportStore(path)
    with pytest.raises(ReportFileError):
        store.all()
    with pytest.raises(ReportFileError):
        store.save(make_report("a"))
    assert path.read_text(encoding="utf-8") == content
