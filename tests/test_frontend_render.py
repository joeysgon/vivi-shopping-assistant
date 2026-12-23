"""Optional render check: draws every screen in jsdom against a real local server.

It is skipped unless you ask for it AND node and jsdom are available:
    (cd /tmp/shop_jsdom && npm install jsdom)     # one time, needs the node from nodejs-wheel-binaries
    RUN_RENDER_CHECK=1 uv run pytest tests/test_frontend_render.py
The script uses a temp data folder (/tmp/shop_86) and port 8767. It never touches data/.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.frontend_helpers import find_node

SCRIPT = Path(__file__).resolve().parent / "frontend" / "run_render_check.sh"
JSDOM_DIR = Path("/tmp/shop_jsdom")


@pytest.mark.skipif(os.environ.get("RUN_RENDER_CHECK") != "1", reason="set RUN_RENDER_CHECK=1 to run")
@pytest.mark.skipif(find_node() is None, reason="node is not available")
@pytest.mark.skipif(not (JSDOM_DIR / "node_modules" / "jsdom").is_dir(), reason="jsdom is not installed")
@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("curl") is None, reason="bash/curl missing")
def test_every_screen_renders_in_both_languages():
    result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
