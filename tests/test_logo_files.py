"""File checks for the Vivi logo: file, inline header logo, logo(), favicon, size, texts."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from shopping_agent.ui_texts import EN_UI, NO_UI

STATIC = Path(__file__).resolve().parent.parent / "src" / "shopping_agent" / "web" / "static"
SVG_NS = "{http://www.w3.org/2000/svg}"

OUTLINE_D = "M22 18v-4a10 10 0 0 1 20 0v4"
CHECK_D = "M23 31l9 14 9-14"
CHECK_COLOUR = "#7C5CFF"

EXPECTED_SHAPES = [
    ("path", {"d": OUTLINE_D, "fill": "none", "stroke": "currentColor",
              "stroke-width": "4", "stroke-linecap": "round"}),
    ("rect", {"x": "8", "y": "18", "width": "48", "height": "38", "rx": "10",
              "fill": "none", "stroke": "currentColor", "stroke-width": "4"}),
    ("path", {"d": CHECK_D, "fill": "none", "stroke": CHECK_COLOUR, "stroke-width": "5",
              "stroke-linecap": "round", "stroke-linejoin": "round"}),
]

FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"]


def _read(rel: str) -> str:
    return (STATIC / rel).read_text(encoding="utf-8")


def _shapes(svg_root):
    return [(child.tag.replace(SVG_NS, ""), dict(child.attrib)) for child in svg_root]


def _header_svg():
    html = _read("index.html")
    match = re.search(r"<svg\b[^>]*\bclass=\"brand-logo\".*?</svg>", html, re.S)
    assert match, "inline header logo not found in index.html"
    return ET.fromstring(match.group(0))


# (1) the logo file
def test_logo_file_matches_request_exactly():
    root = ET.fromstring(_read("assets/vivi-logo.svg"))
    assert root.attrib["viewBox"] == "0 0 64 64"
    assert _shapes(root) == EXPECTED_SHAPES


# (2) inline header logo
def test_inline_header_logo_has_same_shapes_as_file():
    header = _header_svg()
    file_root = ET.fromstring(_read("assets/vivi-logo.svg"))
    assert _shapes(header) == _shapes(file_root) == EXPECTED_SHAPES
    assert header.attrib["viewBox"] == "0 0 64 64"
    assert header.attrib.get("role") == "img"
    assert header.attrib.get("aria-label", "").strip()


# (3) logo() in components.js
def test_logo_function_builds_same_shapes():
    source = _read("components.js")
    start = source.index("export function logo(")
    body = source[start:source.index("\nexport function", start + 1)]
    assert OUTLINE_D in body and CHECK_D in body
    assert body.count('"currentColor"') == 2
    assert CHECK_COLOUR in body
    assert '"stroke-width": "4"' in body and '"stroke-width": "5"' in body
    assert '"stroke-linecap": "round"' in body and '"stroke-linejoin": "round"' in body
    for value in ('x: "8"', 'y: "18"', 'width: "48"', 'height: "38"', 'rx: "10"'):
        assert value in body
    assert 'viewBox: "0 0 64 64"' in body
    assert 'role: "img"' in body
    assert '"aria-label": t("logo_label")' in body


# (4) favicon
def test_favicon_shapes_dark_rule_and_link():
    svg = _read("assets/vivi-favicon.svg")
    assert OUTLINE_D in svg and CHECK_D in svg
    assert CHECK_COLOUR in svg
    assert "prefers-color-scheme: dark" in svg
    stroke_colours = set(re.findall(r"stroke:\s*(#[0-9A-Fa-f]{6})", svg))
    assert len(stroke_colours) == 2
    html = _read("index.html")
    link = re.search(r"<link\b[^>]*rel=\"icon\"[^>]*>", html)
    assert link and "/assets/vivi-favicon.svg" in link.group(0)


# (5) sizes
def test_brand_logo_height_between_36_and_40():
    css = _read("style.css")
    match = re.search(r"\.brand-logo\s*\{[^}]*?\bheight:\s*(\d+(?:\.\d+)?)px", css)
    assert match, ".brand-logo height not found"
    assert 36 <= float(match.group(1)) <= 40


def test_home_empty_state_uses_logo_64():
    home = _read("views/home.js")
    assert "logo(64)" in home
    css = _read("views/home-logo.css")
    assert re.search(r"width:\s*64px", css) and re.search(r"height:\s*64px", css)


# (6) texts
def test_logo_label_in_both_languages():
    assert EN_UI["logo_label"] == "Vivi logo"
    assert NO_UI["logo_label"] == "Vivi-logo"
    assert EN_UI["logo_label"] != NO_UI["logo_label"]
    assert re.search(r"getElementById\(\"brand-logo\"\)\.setAttribute\(\"aria-label\",\s*t\(\"logo_label\"\)\)",
                     _read("app.js"))


# (7) no innerHTML-family calls
def test_no_html_injection_calls():
    for name in ("dom.js", "components.js", "app.js"):
        source = _read(name)
        for word in FORBIDDEN:
            assert word not in source, f"{word} in {name}"
