"""Static checks: the EN/NO buttons live in the nav, below the tab list (task 3.1)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "src" / "shopping_agent" / "web" / "static"


def _read(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def _draw_nav() -> str:
    js = _read("app.js")
    return js[js.index("function drawNav"):js.index("function drawHeader")]


def test_header_has_no_language_buttons():
    html = _read("index.html")
    header = html[html.index("<header"):html.index("</header>")]
    assert "lang-switch" not in header and "lang-en" not in header and "lang-no" not in header


def test_app_js_builds_language_group_with_attributes():
    js = _read("app.js")
    assert '"lang-switch"' in js and '"group"' in js
    assert '"lang-" + code' in js          # ids lang-en and lang-no
    assert '"data-lang"' in js and '"aria-pressed"' in js
    assert '["en", "EN", "lang_en"]' in js and '["no", "NO", "lang_no"]' in js
    assert "switchLanguage(code)" in js


def test_language_group_is_appended_after_tab_list():
    body = _draw_nav()
    assert body.index("nav.appendChild(list)") < body.index("buildLangSwitch()")


def test_tab_order_unchanged():
    js = _read("app.js")
    routes = re.findall(r'\{ route: "(\w+)", key: "tab_', js)
    assert routes == ["home", "wishlist", "watch", "purchases", "assistant"]


def test_css_nav_heights_and_wide_rule():
    css = _read("style.css")
    assert "--nav-height: 116px" in css
    assert "@media (min-width: 900px)" in css
    wide = css[css.index("@media (min-width: 900px)"):]
    assert "#nav .lang-switch" in wide
    assert "var(--nav-height)" not in wide.split("/* Cards */")[0]
