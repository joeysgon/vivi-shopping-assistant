"""Static checks for the Purchases and Watch front end files (no browser)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from shopping_agent.ui_texts import get_ui_texts

from tests.frontend_helpers import static_text_keys

VIEWS = Path(__file__).resolve().parent.parent / "src/shopping_agent/web/static/views"
FILES = ["purchases.js", "watch.js"]
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"]


@pytest.mark.parametrize("name", FILES)
def test_file_exports_render(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    assert "export async function render(container, params)" in source or re.search(
        r"export async function render\(container", source
    )


@pytest.mark.parametrize("name", FILES)
def test_no_forbidden_dom_apis(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    for word in FORBIDDEN:
        assert word not in source, f"{name} uses {word}"


@pytest.mark.parametrize("name", FILES)
def test_no_file_input_or_receipt(name):
    source = (VIEWS / name).read_text(encoding="utf-8").lower()
    assert '"file"' not in source  # file pickers live in components.js only
    if name != "purchases.js":  # Purchases now shows receipts (receipt vault)
        assert "receipt" not in source


@pytest.mark.parametrize("name", FILES)
def test_text_keys_exist(name):
    source = (VIEWS / name).read_text(encoding="utf-8")
    keys = static_text_keys(source)  # t("literal") only; dynamic keys skipped
    assert keys
    for lang in ("en", "no"):
        texts = get_ui_texts(lang)
        missing = [k for k in keys if k not in texts]
        assert not missing, f"{name} missing in {lang}: {missing}"


@pytest.mark.parametrize("name", FILES)
def test_node_syntax(name):
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    result = subprocess.run(["node", "--check", str(VIEWS / name)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
