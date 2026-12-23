"""Run `node --check` on every front end script. Skipped when node is not available."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from tests.frontend_helpers import STATIC, find_node

NODE = find_node()
JS_FILES = sorted(STATIC.rglob("*.js"))


@pytest.mark.skipif(NODE is None, reason="node is not available")
@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: str(p.relative_to(STATIC)))
def test_javascript_syntax(path):
    # The files are ES modules (import/export), so check a temporary copy named .mjs.
    folder = Path(tempfile.mkdtemp(prefix="syntax_check_"))
    try:
        copy = folder / (path.stem + ".mjs")
        shutil.copyfile(path, copy)
        result = subprocess.run([NODE, "--check", str(copy)], capture_output=True, text=True)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    assert result.returncode == 0, result.stderr
