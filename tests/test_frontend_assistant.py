"""Simple structural checks for the Assistant screen (no browser needed)."""

import re
from pathlib import Path

from shopping_agent.ui_texts import get_ui_texts

from tests.frontend_helpers import static_text_keys

VIEW = Path(__file__).resolve().parents[1] / "src/shopping_agent/web/static/views/assistant.js"
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"]


def _source() -> str:
    return VIEW.read_text(encoding="utf-8")


def test_file_exports_render():
    assert VIEW.exists()
    assert "export async function render(container, params)" in _source()


def test_no_forbidden_dom_apis():
    source = _source()
    for word in FORBIDDEN:
        assert word not in source, word


def test_research_post_only_from_click_handler():
    source = _source()
    lines = source.splitlines()
    hits = [i for i, line in enumerate(lines) if "/research" in line and "apiPost" in line]
    assert len(hits) == 1
    # The POST sits in a named function ...
    name = None
    for line in reversed(lines[: hits[0]]):
        m = re.match(r"(?:async )?function (\w+)\(", line)
        if m:
            name = m.group(1)
            break
    assert name == "startResearch"
    # ... which is only called from an onClick handler.
    calls = [line for line in lines if f"{name}(" in line and "function" not in line]
    assert calls and all("onClick" in line for line in calls)


def test_text_keys_exist_in_both_languages():
    keys = static_text_keys(_source())  # dynamic keys are skipped
    assert keys
    for lang in ("en", "no"):
        texts = get_ui_texts(lang)
        missing = [k for k in keys if k not in texts]
        assert not missing, (lang, missing)
    # Dynamic suggestion keys (prefix + number) must exist too.
    for lang in ("en", "no"):
        texts = get_ui_texts(lang)
        for prefix in ("chat_suggestions_item_", "chat_suggestions_all_"):
            for n in (1, 2, 3):
                assert prefix + str(n) in texts
