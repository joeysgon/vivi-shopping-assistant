"""Static checks for the Home and Add views (no browser needed)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from shopping_agent import ui_texts

from tests.frontend_helpers import static_text_keys

VIEWS = Path(__file__).resolve().parent.parent / "src/shopping_agent/web/static/views"
FILES = [VIEWS / "home.js", VIEWS / "add.js"]
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
             "new Function", "dangerouslySetInnerHTML"]
ALLOWED_IMPORTS = {"/dom.js", "/api.js", "/i18n.js", "/components.js"}


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_view_exports_render(path):
    assert path.exists()
    assert re.search(r"export\s+async\s+function\s+render\s*\(\s*container\s*,\s*params", path.read_text("utf-8"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_forbidden_dom_apis(path):
    source = path.read_text("utf-8")
    for word in FORBIDDEN:
        assert word not in source, f"{path.name} uses {word}"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_imports_only_shared_modules(path):
    imports = re.findall(r"from\s+[\"']([^\"']+)[\"']", path.read_text("utf-8"))
    assert imports
    assert set(imports) <= ALLOWED_IMPORTS


@pytest.mark.parametrize("lang", ["en", "no"])
def test_all_text_keys_exist(lang):
    texts = ui_texts.get_ui_texts(lang)
    for path in FILES:
        source = path.read_text("utf-8")
        keys = static_text_keys(source)  # dynamic keys are skipped
        assert keys
        for key in keys:
            assert key in texts, f"{path.name}: missing {key} ({lang})"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_node_syntax_check(path):
    # Read the file as an ES module (it uses import/export) through stdin.
    result = subprocess.run(["node", "--input-type=module", "--check"],
                            input=path.read_text("utf-8"), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
