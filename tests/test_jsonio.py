"""Tests for the safe JSON read/write helpers."""

import pytest

from shopping_agent.jsonio import JsonFileError, read_json, write_json


def test_missing_file_gives_default(tmp_path):
    assert read_json(tmp_path / "nope.json", []) == []


def test_round_trip_with_norwegian_letters(tmp_path):
    path = tmp_path / "sub" / "data.json"  # parent folder is created
    data = {"navn": "Blåbærsyltetøy på øl", "tall": [1, 2]}
    write_json(path, data)
    assert read_json(path, None) == data
    assert "Blåbær" in path.read_text(encoding="utf-8")  # not escaped
    assert [p.name for p in path.parent.iterdir()] == ["data.json"]  # no temp files left


def test_invalid_json_raises_and_file_unchanged(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(JsonFileError):
        read_json(path, {})
    assert path.read_text(encoding="utf-8") == "{not json"


def test_failed_write_removes_temp_file(tmp_path):
    path = tmp_path / "x.json"
    write_json(path, {"a": 1})
    with pytest.raises(TypeError):
        write_json(path, {"a": object()})  # cannot be turned into JSON
    assert read_json(path, None) == {"a": 1}
    assert [p.name for p in tmp_path.iterdir()] == ["x.json"]
