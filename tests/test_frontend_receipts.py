"""Front end checks for the receipt vault: file checks and a Node check of formatSize."""

import json
import re
import subprocess

import pytest

from shopping_agent.ui_texts import get_ui_texts
from tests.frontend_helpers import STATIC, VIEWS, find_node, static_text_keys

NODE = find_node()

SHARED = [STATIC / "components.js", STATIC / "api.js", STATIC / "i18n.js"]
VIEW_FILES = [VIEWS / "purchases.js", VIEWS / "item.js", VIEWS / "home.js"]
ALL_FILES = SHARED + VIEW_FILES

FORBIDDEN = re.compile(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(|new\s+Function\b")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def read(path):
    return path.read_text(encoding="utf-8")


def function_body(source: str, header: str) -> str:
    """Return the text from `header` to the matching closing brace of its block."""
    start = source.index(header)
    open_at = source.index("{", source.index(")", start))
    depth = 0
    for i in range(open_at, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[start : i + 1]
    raise AssertionError("unbalanced braces after " + header)


@pytest.mark.parametrize("path", ALL_FILES, ids=lambda p: p.name)
def test_no_forbidden_dom_functions(path):
    assert not FORBIDDEN.search(read(path)), path.name


def test_view_link_opens_new_tab_safely():
    src = read(STATIC / "components.js")
    assert 'target: "_blank"' in src
    assert 'rel: "noopener noreferrer"' in src


def test_download_link_has_download_attribute_and_query():
    src = read(STATIC / "components.js")
    assert re.search(r'href:\s*base \+ "\?download=1",\s*download:', src)


def test_file_input_type_and_accept():
    src = read(STATIC / "components.js")
    assert 'type: "file"' in src
    assert 'accept: "application/pdf,image/jpeg,image/png,image/webp"' in src
    assert len(re.findall(r"\baccept:", src)) == 1


def test_picker_buttons_have_visible_text_labels():
    src = read(STATIC / "components.js")
    for key in ("btn_add_receipt", "btn_replace_receipt", "btn_add_receipt_again"):
        assert re.search(r'pickButton\(t\("%s"\)\)' % key, src), key
    # pickButton builds a normal text button, not an icon-only control
    assert "const b = button(label," in src


def test_receipt_controls_are_44px_high():
    css = read(STATIC / "style.css")
    rule = re.search(r"\.receipt-pick,\s*\.receipt-input\s*\{([^}]*)\}", css)
    assert rule, "missing .receipt-pick / .receipt-input rule"
    assert re.search(r"min-height:\s*44px", rule.group(1))


def test_receipt_css_uses_only_variables_for_colours():
    css = read(STATIC / "style.css")
    rules = [m for m in re.finditer(r"([^{}]*)\{([^}]*)\}", css) if "receipt" in m.group(1)]
    assert rules
    for m in rules:
        for decl in m.group(2).split(";"):
            if ":" not in decl:
                continue
            prop, value = (s.strip() for s in decl.split(":", 1))
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", value), decl
            if re.search(r"(^|-)(color|background|border|outline)", prop) or prop == "fill":
                named = re.findall(r"\b(?:white|black|red|green|blue|gray|grey|orange|yellow)\b", value)
                assert not named, decl


def test_delete_receipt_confirms_before_deleting():
    src = read(STATIC / "components.js")
    body = function_body(src, "export function receiptPanel")
    confirm_at = body.index("confirmDialog(")
    delete_at = body.index("apiDelete(")
    assert confirm_at < delete_at
    assert "return;" in body[confirm_at:delete_at]  # cancelled answer leaves before the delete


def test_api_upload_sends_name_only_in_header():
    src = read(STATIC / "api.js")
    body = function_body(src, "export async function apiUpload")
    assert '"X-Receipt-Filename": encodeURIComponent(file.name || "")' in body
    assert "body: file" in body
    assert "FormData" not in src
    assert 'method: "PUT"' in body
    assert body.count("file.name") == 1
    assert "send(path," in body  # the path is used as given, no name added to it


def test_purchases_screen_handles_receipt_query_and_delete_warning():
    src = read(VIEWS / "purchases.js")
    assert 'query.get("receipt")' in src
    assert 't("confirm_remove_purchase_with_receipt")' in src
    assert 't("confirm_remove_purchase")' in src


def test_item_screen_goes_to_receipt_prompt_after_purchase():
    src = read(VIEWS / "item.js")
    assert '"#/purchases?receipt=" + encodeURIComponent(newRecord.id)' in src


def test_home_links_to_receipt_prompt():
    src = read(VIEWS / "home.js")
    assert '"#/purchases?receipt=" + encodeURIComponent(record.id)' in src


# i18n.js defines t() and only mentions t("key", ...) in a comment, so it is not checked here.
@pytest.mark.parametrize("path", [p for p in ALL_FILES if p.name != "i18n.js"], ids=lambda p: p.name)
def test_text_keys_exist_in_both_languages_with_same_placeholders(path):
    en, no = get_ui_texts("en"), get_ui_texts("no")
    for key in sorted(static_text_keys(read(path))):
        assert key in en, f"{path.name}: {key} missing in en"
        assert key in no, f"{path.name}: {key} missing in no"
        assert set(PLACEHOLDER.findall(en[key])) == set(PLACEHOLDER.findall(no[key])), key


def test_receipt_keys_used_are_present():
    keys = static_text_keys(read(STATIC / "components.js"))
    for key in ("btn_add_receipt", "btn_replace_receipt", "btn_add_receipt_again", "btn_delete_receipt",
                "btn_view_receipt", "btn_download_receipt", "receipt_saved", "receipt_hint"):
        assert key in keys, key


# ---- Node check of formatSize ----

RUNNER = r"""
import fs from "node:fs";
import { pathToFileURL } from "node:url";
const [, , copy] = process.argv;
const job = JSON.parse(fs.readFileSync(0, "utf8"));
globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
const i18n = await import(pathToFileURL(copy).href);
const out = {};
for (const lang of ["en", "no"]) {
  await i18n.loadTexts(lang);
  out[lang] = job.map((n) => i18n.formatSize(n));
}
process.stdout.write(JSON.stringify(out));
"""

SIZES = [0, 1, 500, 1024, 839680, 1048576, 1258291, 10485760]
EXPECTED = {
    "en": ["1 KB", "1 KB", "1 KB", "1 KB", "820 KB", "1.0 MB", "1.2 MB", "10.0 MB"],
    "no": ["1 KB", "1 KB", "1 KB", "1 KB", "820 KB", "1,0 MB", "1,2 MB", "10,0 MB"],
}


@pytest.mark.skipif(NODE is None, reason="node is not available")
def test_format_size_in_both_languages(tmp_path):
    source = read(STATIC / "i18n.js")
    assert "import " not in source  # no imports to stub: the copy runs as it is
    (tmp_path / "i18n_copy.mjs").write_text(source, encoding="utf-8")
    (tmp_path / "runner.mjs").write_text(RUNNER, encoding="utf-8")
    result = subprocess.run(
        [NODE, str(tmp_path / "runner.mjs"), str(tmp_path / "i18n_copy.mjs")],
        input=json.dumps(SIZES),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == EXPECTED
