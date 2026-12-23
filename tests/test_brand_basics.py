"""File checks for the Vivi brand header, logo files and favicon (task 2.1)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "src" / "shopping_agent" / "web" / "static"
ASSETS = STATIC / "assets"

OUTLINE_PATH = 'd="M22 18v-4a10 10 0 0 1 20 0v4"'
CHECK_PATH = 'd="M23 31l9 14 9-14"'
RECT = 'x="8" y="18" width="48" height="38" rx="10"'


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_asset_files_exist():
    assert (ASSETS / "vivi-logo.svg").is_file()
    assert (ASSETS / "vivi-favicon.svg").is_file()


def test_logo_has_exact_shapes_and_colours():
    svg = _read(ASSETS / "vivi-logo.svg")
    assert OUTLINE_PATH in svg
    assert RECT in svg
    assert CHECK_PATH in svg
    assert svg.count('stroke="currentColor"') == 2
    assert 'stroke="#7C5CFF"' in svg
    assert 'viewBox="0 0 64 64"' in svg


def test_favicon_has_dark_mode_rule_and_purple_check():
    svg = _read(ASSETS / "vivi-favicon.svg")
    assert "@media (prefers-color-scheme: dark)" in svg
    assert "#1F2937" in svg and "#F9FAFB" in svg
    assert OUTLINE_PATH in svg and RECT in svg and CHECK_PATH in svg
    assert 'stroke="#7C5CFF"' in svg


def test_index_html_brand_header():
    html = _read(STATIC / "index.html")
    assert "<title>Vivi</title>" in html
    assert re.search(r'<link rel="icon" type="image/svg\+xml" href="/assets/vivi-favicon\.svg">', html)
    assert 'id="brand"' in html and 'href="#/home"' in html
    assert 'class="brand-logo" id="brand-logo"' in html
    assert OUTLINE_PATH in html and CHECK_PATH in html
    assert 'id="app-subtitle"' in html
    # The language buttons moved into the nav (built by app.js, see test_nav_language.py).
    assert 'id="lang-switch"' not in html
    app_js = _read(STATIC / "app.js")
    draw_nav = app_js[app_js.index("function drawNav"):app_js.index("function drawHeader")]
    assert draw_nav.index("nav.appendChild(list)") < draw_nav.index("buildLangSwitch()")


def test_index_html_has_no_inline_script():
    html = _read(STATIC / "index.html")
    for match in re.finditer(r"<script\b([^>]*)>", html):
        assert "src=" in match.group(1)
    assert not re.search(r"\son\w+=", html)
