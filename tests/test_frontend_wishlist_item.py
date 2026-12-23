"""Static checks for the Wishlist and Item screens (no browser needed)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from shopping_agent.ui_texts import get_ui_texts

from tests.frontend_helpers import static_text_keys

VIEWS = Path(__file__).resolve().parent.parent / "src/shopping_agent/web/static/views"
FILES = ["wishlist.js", "item.js"]
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"]


@pytest.mark.parametrize("name", FILES)
def test_file_exports_render(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    assert re.search(r"export\s+async\s+function\s+render\s*\(\s*container\s*,\s*params", source)


@pytest.mark.parametrize("name", FILES)
def test_no_forbidden_dom_apis(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    for word in FORBIDDEN:
        assert word not in source, f"{name} uses {word}"


@pytest.mark.parametrize("name", FILES)
def test_blank_targets_are_safe(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    for match in re.finditer(r"_blank", source):
        nearby = source[max(0, match.start() - 200): match.end() + 200]
        assert "noopener" in nearby and "noreferrer" in nearby, f"{name}: unsafe _blank"


def test_item_uses_external_link_for_stores():
    source = (VIEWS / "item.js").read_text(encoding="utf-8")
    assert "externalLink(" in source


@pytest.mark.parametrize("name", FILES)
def test_text_keys_exist_in_both_languages(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    keys = static_text_keys(source)  # dynamic keys like "WORD_" + x are skipped
    assert keys
    for lang in ("en", "no"):
        known = get_ui_texts(lang)
        missing = sorted(k for k in keys if k not in known)
        assert not missing, f"{name} missing in {lang}: {missing}"


@pytest.mark.parametrize("name", FILES)
def test_node_syntax_check(name):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    result = subprocess.run([node, "--check", str(VIEWS / name)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
