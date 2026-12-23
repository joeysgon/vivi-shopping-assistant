"""Contrast checks for the light and the dark theme (file checks only, no browser)."""

import re

import pytest
from hypothesis import given, settings, strategies as st

from tests.frontend_helpers import STATIC
from tests.test_frontend_smoke import PAIRS, contrast

STYLE = (STATIC / "style.css").read_text("utf-8")
CSS_FILES = [STATIC / "style.css", *sorted((STATIC / "views").glob("*.css"))]
THEMES = ["light", "dark"]
HEX = r"(#[0-9a-fA-F]{6})\b"


def _block(css: str, selector: str) -> str:
    return re.search(re.escape(selector) + r"\s*\{(.*?)\}", css, flags=re.S).group(1)


def _colours(block: str) -> dict[str, str]:
    return {n: v.upper() for n, v in re.findall(r"(--[\w-]+)\s*:\s*" + HEX, block)}


LIGHT = _colours(_block(STYLE, ":root"))
DARK = _colours(_block(STYLE, ':root[data-theme="dark"]'))
VARS = {"light": LIGHT, "dark": DARK}

# Pairs that are not in the shared PAIRS list of test_frontend_smoke.py
EXTRA_PAIRS = [("--text", "--grey-bg")]
ALL_PAIRS = list(dict.fromkeys([*PAIRS, *EXTRA_PAIRS]))

CASES = [(theme, fg, bg) for theme in THEMES for fg, bg in ALL_PAIRS]


def _ratio(theme: str, fg: str, bg: str) -> float:
    return contrast(VARS[theme][fg], VARS[theme][bg])


# ---------- (1) Property 6 ----------

# Feature: vivi-ui-update, Property 6: Every colour pair is readable in both themes
# **Validates: Requirements 3.8, 3.9**
@settings(max_examples=100, deadline=None)
@given(st.sampled_from(CASES))
def test_property_every_pair_readable_in_both_themes(case):
    theme, fg, bg = case
    assert _ratio(theme, fg, bg) >= 4.5, f"{theme}: {fg} on {bg} = {_ratio(theme, fg, bg):.2f}"


def test_all_pairs_listed_failures():
    failures = [
        f"{theme}: {fg} {VARS[theme][fg]} on {bg} {VARS[theme][bg]} = {_ratio(theme, fg, bg):.2f}"
        for theme, fg, bg in CASES
        if _ratio(theme, fg, bg) < 4.5
    ]
    assert not failures, "\n".join(failures)


# ---------- (2) the pairs the real CSS rules use ----------

def _strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _used_pairs() -> list[tuple[str, str, str, str]]:
    """(file, selector, text variable, background variable); background None when the rule has no own one."""
    found = []
    for path in CSS_FILES:
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", _strip_comments(path.read_text("utf-8"))):
            selector = " ".join(selector.split())
            if selector.startswith(":root") or "::backdrop" in selector:
                continue
            fg = re.search(r"(?<![-\w])color:\s*var\((--[\w-]+)\)", body)
            bg = re.search(r"(?<![-\w])background(?:-color)?:\s*var\((--[\w-]+)\)", body)
            if fg:
                found.append((path.name, selector, fg.group(1), bg.group(1) if bg else None))
    return found


USED = _used_pairs()
STATUS_TEXT = {"--green-text", "--amber-text", "--blue-text", "--grey-text"}


def test_used_pairs_are_found():
    selectors = " ".join(s for _, s, _, _ in USED)
    for needle in [".verdict-close", ".banner", ".btn-primary", ".btn-secondary", ".btn-danger", ".chip-blue",
                   ".stale-note", ".error-box", ".dialog", '.lang-switch button[aria-pressed="true"]',
                   ".theme-toggle", ".nav-link.is-current"]:
        assert needle in selectors, needle
    assert any(f == "item-actions.css" or f == "assistant.css" for f, *_ in USED)


@pytest.mark.parametrize("theme", THEMES)
def test_real_rule_pairs_readable(theme):
    colours = VARS[theme]
    failures = []
    for file, selector, fg, bg in USED:
        if fg not in colours:
            failures.append(f"{file} {selector}: unknown variable {fg}")
            continue
        if bg is not None:
            backgrounds = [bg]
        elif fg in STATUS_TEXT:
            continue  # status text only appears on its own status background
        else:
            backgrounds = ["--card", "--bg"]
        for b in backgrounds:
            if b not in colours:
                failures.append(f"{file} {selector}: unknown variable {b}")
            elif contrast(colours[fg], colours[b]) < 4.5:
                failures.append(f"{file} {selector}: {fg} on {b} = {contrast(colours[fg], colours[b]):.2f}")
    assert not failures, f"{theme}:\n" + "\n".join(failures)


# ---------- (3) light palette is unchanged (Req 3.11) ----------

ORIGINAL_LIGHT = {
    "--bg": "#F7F6F3", "--card": "#FFFFFF", "--text": "#111827", "--muted": "#4B5563",
    "--accent": "#0F766E", "--accent-contrast": "#FFFFFF", "--border": "#E5E7EB",
    "--green-text": "#166534", "--green-bg": "#DCFCE7",
    "--amber-text": "#92400E", "--amber-bg": "#FEF3C7",
    "--blue-text": "#1E40AF", "--blue-bg": "#DBEAFE",
    "--grey-text": "#374151", "--grey-bg": "#F3F4F6",
    "--error-text": "#B91C1C", "--error-bg": "#FEE2E2",
}


def test_light_palette_is_the_original():
    assert LIGHT == ORIGINAL_LIGHT


# ---------- (4) dark block is complete ----------

def test_dark_defines_every_light_colour():
    assert set(LIGHT) <= set(DARK)
    assert set(DARK) == set(LIGHT)


# ---------- (5) logo check mark (graphic, 3:1) ----------

@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("surface", ["--bg", "--card"])
def test_logo_check_mark_contrast(theme, surface):
    assert contrast("#7C5CFF", VARS[theme][surface]) >= 3.0, f"{theme} {surface}"
