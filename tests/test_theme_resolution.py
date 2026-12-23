"""Theme resolution tests: run the real theme.js / theme-init.js in Node (skipped without node)."""

import json
import subprocess

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.frontend_helpers import STATIC, find_node

NODE = find_node()
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not available")

RUNNER = r"""
import fs from "node:fs";
import vm from "node:vm";
import { pathToFileURL } from "node:url";

const [, , themeCopy, initPath] = process.argv;
const job = JSON.parse(fs.readFileSync(0, "utf8"));

let storage = null; // replaced per scenario
const documentElement = { dataset: {} };
const define = (name, value) =>
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
define("document", { documentElement });
define("window", { addEventListener() {}, matchMedia: undefined });
define("localStorage", {
  getItem: (k) => storage.getItem(k),
  setItem: (k, v) => storage.setItem(k, v),
});

const makeStorage = (initial, blocked) => {
  const data = new Map(Object.entries(initial || {}));
  return {
    data,
    getItem(k) { if (blocked) throw new Error("blocked"); return data.has(k) ? data.get(k) : null; },
    setItem(k, v) { if (blocked) throw new Error("blocked"); data.set(k, String(v)); },
  };
};

const theme = await import(pathToFileURL(themeCopy).href);

function runInit(saved, systemDark, blocked) {
  const store = makeStorage(saved === undefined ? {} : { "vivi-theme": saved }, blocked);
  const doc = { documentElement: { dataset: {} } };
  const ctx = {
    document: doc,
    localStorage: { getItem: (k) => store.getItem(k) },
    window: { matchMedia: () => ({ matches: systemDark }) },
    matchMedia: () => ({ matches: systemDark }),
  };
  vm.runInNewContext(fs.readFileSync(initPath, "utf8"), ctx);
  return doc.documentElement.dataset.theme;
}

const out = {};
if (job.kind === "resolve") {
  out.results = job.cases.map(([saved, dark]) => theme.resolveTheme(saved, dark));
} else if (job.kind === "set") {
  storage = makeStorage({}, false);
  theme.setTheme("dark");
  out.theme = documentElement.dataset.theme;
  out.stored = storage.data.get("vivi-theme");
} else if (job.kind === "blocked") {
  storage = makeStorage({}, true);
  documentElement.dataset.theme = "light";
  theme.setTheme("dark");
  out.afterSet = documentElement.dataset.theme;
  out.toggled = theme.toggleTheme();
  out.afterToggle = documentElement.dataset.theme;
} else if (job.kind === "toggle") {
  storage = makeStorage({}, false);
  documentElement.dataset.theme = "light";
  const first = theme.toggleTheme();
  const second = theme.toggleTheme();
  out.sequence = [first, second];
} else if (job.kind === "init") {
  out.theme = runInit(job.saved === null ? undefined : job.saved, job.systemDark, job.blocked);
}
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def runner(tmp_path_factory):
    """Write the runner and a copy of theme.js whose imports are replaced by stubs."""
    folder = tmp_path_factory.mktemp("theme_runner")
    source = (STATIC / "theme.js").read_text(encoding="utf-8")
    stubbed = source.replace(
        'import { el, clear } from "/dom.js";',
        "const el = () => ({}); const clear = () => {};",
    ).replace('import { t } from "/i18n.js";', "const t = (k) => k;")
    assert "/dom.js" not in stubbed and "/i18n.js" not in stubbed
    (folder / "theme_copy.mjs").write_text(stubbed, encoding="utf-8")
    (folder / "runner.mjs").write_text(RUNNER, encoding="utf-8")
    return folder


def run_node(runner, job):
    result = subprocess.run(
        [NODE, str(runner / "runner.mjs"), str(runner / "theme_copy.mjs"), str(STATIC / "theme-init.js")],
        input=json.dumps(job),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def expected(saved, system_dark):
    if saved in ("light", "dark"):
        return saved
    return "dark" if system_dark else "light"


saved_values = st.one_of(st.sampled_from(["light", "dark", None, ""]), st.text(max_size=12))


# Feature: vivi-ui-update, Property 5: Theme resolution
# **Validates: Requirements 5.11, 6.9, 7.5, 8.3**
@settings(max_examples=100, deadline=None)
@given(st.lists(st.tuples(saved_values, st.booleans()), min_size=1, max_size=30))
def test_property_theme_resolution(runner, cases):
    got = run_node(runner, {"kind": "resolve", "cases": [list(c) for c in cases]})["results"]
    assert got == [expected(s, d) for s, d in cases]


def test_resolve_examples(runner):
    cases = [["light", True], ["dark", False], [None, True], [None, False], ["", True], ["Dark", False]]
    got = run_node(runner, {"kind": "resolve", "cases": cases})["results"]
    assert got == ["light", "dark", "dark", "light", "dark", "light"]


def test_set_theme_writes_attribute_and_storage(runner):
    out = run_node(runner, {"kind": "set"})
    assert out == {"theme": "dark", "stored": "dark"}


def test_blocked_storage_does_not_throw(runner):
    out = run_node(runner, {"kind": "blocked"})
    assert out == {"afterSet": "dark", "toggled": "light", "afterToggle": "light"}


def test_toggle_flips(runner):
    assert run_node(runner, {"kind": "toggle"})["sequence"] == ["dark", "light"]


@pytest.mark.parametrize(
    ("saved", "system_dark", "blocked", "want"),
    [
        ("dark", False, False, "dark"),
        ("light", True, False, "light"),
        ("nonsense", True, False, "dark"),
        ("nonsense", False, False, "light"),
        (None, True, False, "dark"),
        ("dark", False, True, "light"),
        ("light", True, True, "dark"),
    ],
)
def test_theme_init_script(runner, saved, system_dark, blocked, want):
    out = run_node(runner, {"kind": "init", "saved": saved, "systemDark": system_dark, "blocked": blocked})
    assert out["theme"] == want
