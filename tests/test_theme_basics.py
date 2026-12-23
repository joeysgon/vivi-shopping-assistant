"""File checks for the light / dark theme (no browser needed)."""

import re

import pytest

from shopping_agent.ui_texts import EN_UI, NO_UI
from tests.frontend_helpers import STATIC
from tests.test_frontend_smoke import PAIRS, contrast

INDEX = (STATIC / "index.html").read_text("utf-8")
STYLE = (STATIC / "style.css").read_text("utf-8")
THEME_FILES = ["theme-init.js", "theme.js"]
SIZE_VARIABLES = {"--radius", "--nav-height", "--side-width"}


def _block(selector: str) -> str:
    return re.search(re.escape(selector) + r"\s*\{(.*?)\n\}", STYLE, flags=re.S).group(1)


def _colours(block: str) -> dict[str, str]:
    return {n: v.upper() for n, v in re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})\b", block)}


def test_theme_init_is_in_head_before_stylesheet():
    head = INDEX.split("</head>")[0]
    assert '<script src="/theme-init.js"></script>' in head
    assert head.index("/theme-init.js") < head.index("/style.css")
    assert 'name="color-scheme" content="light dark"' in head


def test_no_inline_script_and_no_defer_on_init():
    for script in re.findall(r"<script\b[^>]*>(.*?)</script>", INDEX, flags=re.S):
        assert script.strip() == ""
    init_tag = re.search(r"<script[^>]*theme-init\.js[^>]*>", INDEX).group(0)
    assert "defer" not in init_tag and "module" not in init_tag


@pytest.mark.parametrize("name", THEME_FILES)
def test_local_storage_only_inside_try(name):
    source = (STATIC / name).read_text("utf-8")
    for match in re.finditer(r"localStorage\.", source):
        before = source[: match.start()]
        # the closest "try {" before it must not be closed yet
        assert "try {" in before[-120:], f"{name}: localStorage outside try"


@pytest.mark.parametrize("name", THEME_FILES)
def test_no_inner_html(name):
    assert "innerHTML" not in (STATIC / name).read_text("utf-8")


def test_toggle_button_in_header():
    header = re.search(r"<header\b.*?</header>", INDEX, flags=re.S).group(0)
    assert re.search(r'<button[^>]*id="theme-toggle"[^>]*class="theme-toggle"[^>]*aria-pressed="false"', header)
    assert header.index("</a>") < header.index("theme-toggle")


def test_dark_block_covers_every_light_variable():
    light = _block(":root")
    dark = _block(':root[data-theme="dark"]')
    assert "color-scheme: light" in light and "color-scheme: dark" in dark
    names = set(re.findall(r"(--[\w-]+)\s*:", light)) - SIZE_VARIABLES
    missing = [n for n in names if not re.search(re.escape(n) + r"\s*:", dark)]
    assert not missing, missing


@pytest.mark.parametrize("fg,bg", PAIRS)
def test_dark_palette_contrast(fg, bg):
    colours = _colours(_block(':root[data-theme="dark"]'))
    assert contrast(colours[fg], colours[bg]) >= 4.5, f"{fg} on {bg}"


def test_app_wires_the_toggle():
    app = (STATIC / "app.js").read_text("utf-8")
    assert 'from "/theme.js"' in app and "initThemeToggle" in app and "theme-toggle" in app


def test_theme_texts_in_both_languages():
    for texts in (EN_UI, NO_UI):
        assert texts["theme_to_dark"] and texts["theme_to_light"]
