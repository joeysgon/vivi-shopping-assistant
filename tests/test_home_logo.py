"""Static checks: the Home welcome state shows the 64px logo."""

import re
from pathlib import Path

VIEWS = Path(__file__).resolve().parent.parent / "src/shopping_agent/web/static/views"
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
             "new Function", "dangerouslySetInnerHTML"]


def test_home_imports_and_calls_logo_64():
    source = (VIEWS / "home.js").read_text("utf-8")
    assert re.search(r"import\s*\{[^}]*\blogo\b[^}]*\}\s*from\s*[\"']/components\.js[\"']", source)
    # logo(64) is used inside the empty state branch
    empty_branch = source.split("!data.has_items", 1)[1]
    assert "logo(64)" in empty_branch.split("return;", 1)[0]


def test_home_uses_no_forbidden_dom_functions():
    source = (VIEWS / "home.js").read_text("utf-8")
    for word in FORBIDDEN:
        assert word not in source


def test_home_logo_css_exists_and_is_linked():
    assert (VIEWS / "home-logo.css").is_file()
    assert "/views/home-logo.css" in (VIEWS / "home.js").read_text("utf-8")
