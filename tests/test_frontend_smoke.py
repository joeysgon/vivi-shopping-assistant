"""Smoke tests for the front end files. They only read files (no browser, no node)."""

import re

import pytest

from shopping_agent.web import app as web_app
from tests.frontend_helpers import STATIC, VIEWS

JS_FILES = sorted(STATIC.rglob("*.js"))
CSS_FILES = sorted(STATIC.rglob("*.css"))
INDEX = (STATIC / "index.html").read_text("utf-8")
STYLE = (STATIC / "style.css").read_text("utf-8")
APP_JS = (STATIC / "app.js").read_text("utf-8")

# Words that must not appear in any script (this also catches them in comments, on purpose).
FORBIDDEN = [
    r"innerHTML", r"outerHTML", r"insertAdjacentHTML", r"document\.write",
    r"\beval\s*\(", r"new\s+Function", r"set(Timeout|Interval)\s*\(\s*[\"'`]",
]


def test_js_files_found():
    names = {p.name for p in JS_FILES}
    assert {"app.js", "dom.js", "api.js", "i18n.js", "components.js"} <= names
    assert len(JS_FILES) >= 11


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: str(p.relative_to(STATIC)))
def test_no_unsafe_apis(path):
    source = path.read_text("utf-8")
    for pattern in FORBIDDEN:
        assert not re.search(pattern, source), f"{path.name} matches {pattern}"


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: str(p.relative_to(STATIC)))
def test_blank_has_noopener_noreferrer(path):
    source = path.read_text("utf-8")
    for match in re.finditer(r"_blank", source):
        near = source[max(0, match.start() - 200): match.end() + 200]
        assert "noopener noreferrer" in near, f"{path.name}: _blank without noopener noreferrer"


def test_html_blank_has_noopener_noreferrer():
    for tag in re.findall(r"<a\b[^>]*>", INDEX):
        if "_blank" in tag:
            assert "noopener noreferrer" in tag


# ---------- colours ----------

def _variables(css: str) -> dict[str, str]:
    # Only the light block (:root { ... }); the dark block has its own test in test_theme_basics.py.
    light = re.search(r":root\s*\{(.*?)\}", css, flags=re.S).group(1)
    return {name: value.upper() for name, value in re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})\b", light)}


def _luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_contrast_helper_known_values():
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)


# (foreground variable, background variable). Taken from the rules in style.css.
PAIRS = [
    ("--text", "--bg"), ("--text", "--card"),
    ("--muted", "--bg"), ("--muted", "--card"), ("--muted", "--grey-bg"),
    ("--accent", "--bg"), ("--accent", "--card"),
    ("--accent-contrast", "--accent"),
    ("--green-text", "--green-bg"),   # verdict good_moment / at_budget, chip-green
    ("--amber-text", "--amber-bg"),   # verdict close, chip-amber, stale note
    ("--grey-text", "--grey-bg"),     # verdict wait / not_researched, chip
    ("--blue-text", "--blue-bg"),     # banner, badge-info, chip-blue
    ("--error-text", "--error-bg"),   # error box
    ("--error-text", "--card"),       # error text, danger button
    ("--error-text", "--bg"),
]


@pytest.mark.parametrize("fg,bg", PAIRS)
def test_palette_contrast(fg, bg):
    colours = _variables(STYLE)
    assert fg in colours and bg in colours
    assert contrast(colours[fg], colours[bg]) >= 4.5, f"{fg} on {bg}"


def test_verdict_classes_use_the_checked_pairs():
    # Every verdict-* rule must use a text/bg pair that is listed above.
    for selector, body in re.findall(r"(\.verdict-[^{]+)\{([^}]*)\}", STYLE):
        fg = re.search(r"(?<![-\w])color:\s*var\((--[\w-]+)\)", body)
        bg = re.search(r"background:\s*var\((--[\w-]+)\)", body)
        assert fg and bg, selector
        assert (fg.group(1), bg.group(1)) in PAIRS, selector


# ---------- index.html ----------

def test_index_basics():
    assert re.search(r"<html[^>]*\blang=", INDEX)
    assert re.search(r'<meta[^>]*name="viewport"', INDEX)
    assert "<main" in INDEX
    assert "<nav" in INDEX


def test_index_has_no_inline_script_or_handlers():
    for script in re.findall(r"<script\b[^>]*>(.*?)</script>", INDEX, flags=re.S):
        assert script.strip() == ""
    for tag in re.findall(r"<script\b[^>]*>", INDEX):
        assert "src=" in tag
    assert not re.search(r"<[a-z][^>]*\son[a-z]+\s*=", INDEX, flags=re.I)


def test_no_file_input():
    # File pickers exist only for receipts, and only inside components.js (receiptPanel).
    for path in [STATIC / "index.html", *JS_FILES]:
        if path.name == "components.js":
            continue
        text = path.read_text("utf-8")
        assert not re.search(r"""type=["']file["']""", text)
        assert not re.search(r"""["']file["']""", text), path.name


def test_no_external_urls_for_assets():
    # Scripts, styles and fonts come from this server only (no CDN).
    for tag in re.findall(r"<(?:script|link)\b[^>]*>", INDEX):
        assert not re.search(r"""(?:src|href)=["']\s*(?:https?:)?//""", tag), tag
    for path in CSS_FILES:
        css = path.read_text("utf-8")
        assert not re.search(r"url\(\s*[\"']?(?:https?:)?//", css), path.name
        assert not re.search(r"@import\s+(?:url\()?[\"']?(?:https?:)?//", css), path.name


# ---------- style.css ----------

def test_touch_targets_focus_and_reduced_motion():
    assert re.search(r"button[^{]*\{[^}]*min-height:\s*44px", STYLE)
    assert re.search(r"nav a[^{]*\{[^}]*min-height:\s*44px", STYLE)
    assert re.search(r"input[^{]*\{[^}]*min-height:\s*44px", STYLE)
    assert ":focus-visible" in STYLE
    assert "@media (prefers-reduced-motion: reduce)" in STYLE


# ---------- app.js ----------

def test_five_tabs_in_order():
    block = re.search(r"const TABS = \[(.*?)\];", APP_JS, flags=re.S).group(1)
    assert re.findall(r'route:\s*"(\w+)"', block) == ["home", "wishlist", "watch", "purchases", "assistant"]


def test_add_and_item_routes_exist():
    block = re.search(r"const VIEW_FILES = \{(.*?)\};", APP_JS, flags=re.S).group(1)
    mapping = dict(re.findall(r"(\w+):\s*\"(\w+)\"", block))
    assert {"add", "item", "watch"} <= set(mapping)


def test_every_mapped_view_file_exists():
    block = re.search(r"const VIEW_FILES = \{(.*?)\};", APP_JS, flags=re.S).group(1)
    for name in re.findall(r"\w+:\s*\"(\w+)\"", block):
        assert (VIEWS / f"{name}.js").is_file(), name


def test_every_view_has_render_export():
    for path in VIEWS.glob("*.js"):
        assert "export async function render(" in path.read_text("utf-8"), path.name


# ---------- served folder ----------

def test_app_mounts_this_static_folder():
    assert web_app.STATIC_DIR == STATIC or str(web_app.STATIC_DIR) == str(STATIC)
