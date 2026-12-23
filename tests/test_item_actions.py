"""File checks for the item page action row (task 5.3). No browser needed."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from shopping_agent import ui_texts
from tests.frontend_helpers import STATIC, VIEWS, find_node, static_text_keys

ITEM_JS = VIEWS / "item.js"
ITEM_CSS = VIEWS / "item-actions.css"
UI_SOURCE = Path(ui_texts.__file__).read_text("utf-8")
FORBIDDEN = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"]


@pytest.fixture(scope="module")
def source() -> str:
    return ITEM_JS.read_text("utf-8")


def _function_body(src: str, signature: str) -> str:
    """Text of a function from its signature to the matching closing brace."""
    start = src.index(signature)
    open_at = src.index("{", start)
    depth = 0
    for pos in range(open_at, len(src)):
        if src[pos] == "{":
            depth += 1
        elif src[pos] == "}":
            depth -= 1
            if depth == 0:
                return src[start:pos + 1]
    raise AssertionError("unbalanced braces after " + signature)


@pytest.fixture(scope="module")
def action_row(source) -> str:
    return _function_body(source, "function actionRow(")


# ---------- (1) one action row everywhere, old bottom block gone ----------

def test_action_row_is_used_for_cards_and_header(source):
    assert "function actionRow(" in source
    option_card = _function_body(source, "function optionCard(")
    header = _function_body(source, "function header(")
    assert "actionRow({ kind: option.is_original ? \"reference\" : \"option\", option })" in option_card
    assert re.search(r"item\.report\s*\?\s*null\s*:\s*actionRow\(\{\s*kind:\s*\"item\"\s*\}\)", header)
    # Every call site is inside optionCard or header (or the definition itself).
    calls = [m.start() for m in re.finditer(r"\bactionRow\(", source)]
    assert len(calls) == 3  # definition + 2 calls


def test_old_bottom_action_block_is_gone(source):
    assert "item-actions" not in source.replace("/views/item-actions.css", "")
    draw = _function_body(source, "function draw(")
    assert "button(" not in draw
    assert "actionRow" not in draw
    # Mark as purchased is built in exactly one place: the action row.
    assert source.count("t(\"btn_mark_purchased\")") == 1
    assert "t(\"btn_mark_purchased\")" in _function_body(source, "function actionRow(")


# ---------- (2) order and purchased rule ----------

def test_action_order(action_row):
    positions = [action_row.index(f't("{key}")') for key in
                 ("btn_mark_purchased", "item_ask_assistant", "btn_edit", "btn_remove")]
    assert positions == sorted(positions)
    assert len(set(positions)) == 4


def test_mark_purchased_skipped_when_purchased(action_row):
    assert re.search(r'item\.status\s*!==\s*"purchased"\s*\?\s*button\(t\("btn_mark_purchased"\)', action_row)
    assert action_row.index('item.status !== "purchased"') < action_row.index('t("btn_mark_purchased")')


# ---------- (3) assistant link ----------

def test_about_only_for_option_targets(action_row):
    assert action_row.count("about=") == 1
    guard = re.search(r'if\s*\(\s*target\.kind\s*===\s*"option"\s*\)\s*\{[^}]*about=', action_row, re.S)
    assert guard, "about= must be built only inside the option branch"
    assert "item=" in action_row and "+ about" in action_row


# ---------- (4) remove ----------

def test_remove_on_alternative_hides_with_confirmation(source, action_row):
    assert re.search(r'target\.kind\s*===\s*"option"\s*\?\s*\(\)\s*=>\s*hideOption\(option\)\s*:\s*removeItem', action_row)
    hide = _function_body(source, "async function hideOption(")
    assert "confirmDialog(t(\"confirm_hide_option\"" in hide
    assert "apiPost(apiPath + \"/options/\" + encodeURIComponent(option.index) + \"/hide\"" in hide
    assert hide.index("confirmDialog") < hide.index("apiPost")


def test_remove_on_reference_or_item_removes_item(source):
    remove = _function_body(source, "async function removeItem(")
    assert "confirm_remove_item" in remove
    assert "apiDelete(apiPath)" in remove


# ---------- (5) option_index in the purchase body ----------

def test_option_index_in_body_only_from_submit_handler(source):
    form = _function_body(source, "function purchaseForm(")
    submit = form[form.index('form.addEventListener("submit"'):]
    assert source.count("body.option_index") == 1  # only the assignment in the submit handler
    assert "body.option_index = state.purchase.option_index" in submit
    assert "apiPost(apiPath + \"/purchase\", body)" in submit
    # Not in the click path that opens the form, and not in the action row.
    assert "body" not in _function_body(source, "function actionRow(")
    open_purchase = _function_body(source, "async function openPurchase(")
    assert "apiPost" not in open_purchase and "body" not in open_purchase
    # Only one request body is built for /purchase.
    assert len(re.findall(r"apiPost\(apiPath \+ \"/purchase\"", source)) == 1


# ---------- (6) card keeps its other buttons ----------

def test_open_in_store_and_details_toggle_remain(source):
    card_src = _function_body(source, "function optionCard(")
    assert re.search(r'externalLink\(option\.store_link,\s*t\("btn_open_store"\)', card_src)
    assert 't("btn_show_details")' in card_src
    assert 't("btn_hide_details")' in card_src


# ---------- (7) CSS ----------

def test_css_rules():
    css = ITEM_CSS.read_text("utf-8")
    assert "position: sticky" in css
    assert "flex-wrap" in css
    assert "44px" in css
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css), "use CSS variables, not hex colours"
    assert not re.search(r"\b(rgb|rgba|hsl|hsla)\(", css)


# ---------- (8) forbidden functions, text keys, placeholders ----------

@pytest.mark.parametrize("word", FORBIDDEN)
def test_no_forbidden_dom_functions(source, word):
    assert word not in source


@pytest.mark.parametrize("lang", ["en", "no"])
def test_every_literal_key_exists(source, lang):
    keys = static_text_keys(source)
    assert {"item_ask_assistant", "btn_edit", "btn_remove", "btn_mark_purchased"} <= keys
    missing = sorted(k for k in keys if k not in ui_texts.get_ui_texts(lang))
    assert not missing, missing


def _block_keys() -> list[str]:
    blocks = re.findall(r"# --- item actions \(task 5\.1\) ---(.*?)# --- end item actions block ---",
                        UI_SOURCE, re.S)
    assert len(blocks) == 2, "expected the block in both languages"
    keys = []
    for block in blocks:
        keys.extend(re.findall(r'^\s*"([A-Za-z0-9_]+)":', block, re.M))
    return sorted(set(keys))


def test_new_keys_have_same_placeholders():
    keys = _block_keys()
    assert keys
    en, no = ui_texts.get_ui_texts("en"), ui_texts.get_ui_texts("no")
    for key in keys:
        assert key in en and key in no, key
        assert set(re.findall(r"\{(\w+)\}", en[key])) == set(re.findall(r"\{(\w+)\}", no[key])), key
        assert no[key].strip()


# ---------- syntax ----------

@pytest.mark.skipif(find_node() is None, reason="node is not available")
def test_item_js_syntax():
    folder = Path(tempfile.mkdtemp(prefix="syntax_check_"))
    try:
        copy = folder / "item.mjs"
        shutil.copyfile(ITEM_JS, copy)
        result = subprocess.run([find_node(), "--check", str(copy)], capture_output=True, text=True)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    assert result.returncode == 0, result.stderr
    assert STATIC.is_dir()
