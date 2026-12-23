"""Example tests for settings (Requirements 8.4, 10.1, 10.5)."""

from pathlib import Path

import pytest

from shopping_agent import config
from shopping_agent.config import (
    AWS_REGION,
    DEFAULT_MODEL_ID,
    DEFAULT_WISHLIST_PATH,
    MissingSettingError,
    load_settings,
)


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    """Keep a real .env and real env vars out of every test."""
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    monkeypatch.delenv("WISHLIST_PATH", raising=False)


def test_default_model_id_when_unset():
    assert load_settings().model_id == DEFAULT_MODEL_ID


def test_model_id_from_environment(monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "my.custom.model")
    assert load_settings().model_id == "my.custom.model"


def test_empty_model_id_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "  ")
    assert load_settings().model_id == DEFAULT_MODEL_ID


def test_default_wishlist_path():
    assert load_settings().wishlist_path == Path(DEFAULT_WISHLIST_PATH)
    assert load_settings().wishlist_path == Path("data/wishlist.json")


def test_wishlist_path_from_environment(monkeypatch):
    monkeypatch.setenv("WISHLIST_PATH", "other/list.json")
    assert load_settings().wishlist_path == Path("other/list.json")


def test_region_is_always_frankfurt(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    assert load_settings().aws_region == "eu-central-1"
    assert AWS_REGION == "eu-central-1"


def test_missing_setting_error_names_the_setting():
    err = MissingSettingError("SOME_SETTING")
    assert err.name == "SOME_SETTING"
    assert "SOME_SETTING" in str(err)


def test_language_default_and_value(monkeypatch):
    monkeypatch.delenv("LANGUAGE", raising=False)
    assert load_settings().language == "en"
    monkeypatch.setenv("LANGUAGE", " NO ")
    assert load_settings().language == "no"
    monkeypatch.setenv("LANGUAGE", "fr")
    assert load_settings().language == "en"


LIMIT_VARS = {
    "RESEARCH_TIME_LIMIT_SECONDS": ("research_time_limit_seconds", 360),
    "RESEARCH_MAX_PAGE_READS": ("research_max_page_reads", 20),
    "RESEARCH_MAX_SEARCHES": ("research_max_searches", 25),
}


@pytest.mark.parametrize("env_name", LIMIT_VARS)
def test_research_limits_defaults_and_values(monkeypatch, env_name):
    field, default = LIMIT_VARS[env_name]
    monkeypatch.delenv(env_name, raising=False)
    assert getattr(load_settings(), field) == default
    monkeypatch.setenv(env_name, " 42 ")
    assert getattr(load_settings(), field) == 42


@pytest.mark.parametrize("bad", ["", "  ", "abc", "0", "-5", "1.5"])
@pytest.mark.parametrize("env_name", LIMIT_VARS)
def test_research_limits_invalid_fall_back(monkeypatch, env_name, bad):
    field, default = LIMIT_VARS[env_name]
    monkeypatch.setenv(env_name, bad)
    assert getattr(load_settings(), field) == default
