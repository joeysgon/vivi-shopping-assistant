"""Basic dashboard tests: language, texts, local-only security, error shape."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shopping_agent import preferences, texts
from shopping_agent.config import Settings
from shopping_agent.web import __main__ as web_main
from shopping_agent.web.app import create_app


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data_dir):
    settings = Settings(aws_region="eu-central-1", model_id="m",
                        wishlist_path=data_dir / "wishlist.json")
    return TestClient(create_app(settings, data_dir=data_dir))


def test_texts_both_languages(client):
    en = client.get("/api/texts?lang=en")
    no = client.get("/api/texts?lang=no")
    assert en.status_code == 200 and no.status_code == 200
    assert en.json() != no.json()
    assert client.get("/api/texts").json() == en.json()  # default = current language


def test_texts_bad_code(client):
    r = client.get("/api/texts?lang=xx")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "unsupported_language"


def test_language_get_and_put_saves_file(client, data_dir):
    assert client.get("/api/language").json() == {"language": "en", "supported": ["en", "no"]}
    r = client.put("/api/language", json={"language": "no"})
    assert r.status_code == 200 and r.json()["language"] == "no"
    assert texts.get_language() == "no"
    assert preferences.load_language(data_dir / "preferences.json") == "no"


def test_language_put_unknown(client, data_dir):
    r = client.put("/api/language", json={"language": "fr"})
    assert r.status_code == 400
    assert r.json()["error"]["message"] == texts.LANGUAGE_UNSUPPORTED.format(languages="en, no")
    assert not (data_dir / "preferences.json").exists()


def test_saved_language_wins_at_start(data_dir):
    preferences.save_language(data_dir / "preferences.json", "no")
    settings = Settings(aws_region="eu-central-1", model_id="m",
                        wishlist_path=data_dir / "wishlist.json", language="en")
    create_app(settings, data_dir=data_dir)
    assert texts.get_language() == "no"


def test_foreign_origin_and_host_rejected(client):
    r = client.get("/api/language", headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"
    r = client.get("/api/language", headers={"Host": "evil.example"})
    assert r.status_code == 403
    ok = client.get("/api/language", headers={"Origin": "http://localhost:8000",
                                              "Host": "127.0.0.1:8000"})
    assert ok.status_code == 200


def test_no_secrets_in_responses(client, monkeypatch):
    monkeypatch.setenv("AWS_PROFILE", "SECRET-PROFILE-XYZ")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "SECRET-KEY-XYZ")
    for path in ("/api/texts", "/api/language", "/api/texts?lang=zz", "/"):
        assert "SECRET-" not in client.get(path).text
    bad = client.put("/api/language", json={})
    assert "SECRET-" not in bad.text


def test_validation_error_shape(client):
    r = client.put("/api/language", json={})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "invalid_request"
    assert "language" in error["fields"]


def test_static_index_served(client):
    assert client.get("/").status_code == 200


def test_binds_to_localhost_only():
    assert web_main.HOST == "127.0.0.1"


def test_port_from_env(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PORT", "9001")
    assert web_main.get_port() == 9001
    monkeypatch.setenv("DASHBOARD_PORT", "abc")
    assert web_main.get_port() == 8000
