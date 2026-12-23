// render_check.mjs - draws every screen in a fake browser (jsdom) against a running dashboard.
// Every screen is drawn in both languages (en, no) and both themes (light, dark).
//
// Needs these environment variables (the script run_render_check.sh sets them):
//   BASE_URL     address of a running dashboard that uses a TEMP data folder, e.g. http://127.0.0.1:8767
//   STATIC_DIR   the web/static folder
//   JSDOM_DIR    a folder where `npm install jsdom` was done
//   REPORTS_PATH the reports.json file of that temp data folder (test reports are written there)
// Exit code 0 = all good, 1 = at least one problem (printed).
import { createRequire } from "node:module";
import { register } from "node:module";
import { writeFileSync, readFileSync, readdirSync, unlinkSync } from "node:fs";
import { pathToFileURL } from "node:url";
import path from "node:path";

const { BASE_URL, STATIC_DIR, JSDOM_DIR, REPORTS_PATH } = process.env;
for (const [name, value] of Object.entries({ BASE_URL, STATIC_DIR, JSDOM_DIR, REPORTS_PATH })) {
  if (!value) { console.error("Missing env " + name); process.exit(2); }
}
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE_URL)) { console.error("BASE_URL must be local"); process.exit(2); }

const { JSDOM } = createRequire(JSDOM_DIR + "/")("jsdom");
register("./loader_hooks.mjs", import.meta.url);

const problems = [];
const report = (msg) => { problems.push(msg); console.log("PROBLEM: " + msg); };
const LANGS = ["en", "no"];
const THEMES = ["light", "dark"];

// ----- talking to the real server -----
const realFetch = globalThis.fetch;
const api = async (method, path, body) => {
  const res = await realFetch(BASE_URL + path, {
    method, headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  if (!res.ok) throw new Error(method + " " + path + " -> " + res.status + " " + text);
  return text ? JSON.parse(text) : null;
};

// ----- fake browser globals -----
function setGlobal(name, value) {
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
}

const HTML = readFileSync(path.join(STATIC_DIR, "index.html"), "utf8");

function makeBrowser(hash, theme) {
  const dom = new JSDOM(HTML, { url: BASE_URL + "/" + hash, pretendToBeVisual: true });
  const w = dom.window;
  w.document.documentElement.dataset.theme = theme; // what theme-init.js does in a real browser
  setGlobal("window", w);
  setGlobal("document", w.document);
  setGlobal("location", w.location);
  setGlobal("history", w.history);
  setGlobal("navigator", w.navigator);
  for (const name of ["Node", "HTMLElement", "Element", "Event", "CustomEvent", "HTMLDialogElement"]) {
    setGlobal(name, w[name]);
  }
  // Paths like "/api/texts" go to the real server.
  const wrapped = (url, options) => realFetch(typeof url === "string" && url.startsWith("/") ? BASE_URL + url : url, options);
  setGlobal("fetch", wrapped);
  w.fetch = wrapped;
  return dom;
}

// "name?x=1" loads a new copy of the file (used for app.js, once per fake browser).
const importStatic = (name) => {
  const [file, query] = name.split("?");
  return import(pathToFileURL(path.join(STATIC_DIR, file)).href + (query ? "?" + query : ""));
};

// Wait until no "loading" spinner is left (or 4 seconds pass).
async function settle(container) {
  for (let i = 0; i < 80; i++) {
    if (!container.querySelector(".loading-box")) { await new Promise((r) => setTimeout(r, 30)); if (!container.querySelector(".loading-box")) return; }
    await new Promise((r) => setTimeout(r, 50));
  }
}

function checkText(label, text, rawKeys) {
  if (!text.trim()) return report(label + ": empty screen");
  for (const bad of ["undefined", "[object Object]", "NaN"]) {
    if (text.includes(bad)) report(label + ": contains " + bad + " -> " + around(text, bad));
  }
  const placeholder = text.match(/\{\w+\}/);
  if (placeholder) report(label + ": unfilled placeholder " + placeholder[0]);
  for (const key of rawKeys) {
    if (new RegExp("(^|[^A-Za-z0-9_])" + key + "([^A-Za-z0-9_]|$)").test(text)) report(label + ": raw key shown: " + key);
  }
}
const around = (text, bad) => JSON.stringify(text.slice(Math.max(0, text.indexOf(bad) - 30), text.indexOf(bad) + 40));
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m));

// ----- data: items made through the real API, reports written to the temp folder -----
function reportFor(itemId, createdAt) {
  const option = (name, original, price, store) => ({
    name, is_original: original, price, currency: "NOK", store_name: store,
    store_link: "https://example.com/" + store, price_checked_at: createdAt.replace(" ", "T") + ":00",
    stock_status: "in stock", delivery_info: "2 days", pros: ["Good screen"], cons: ["Heavy"],
    why_consider: original ? null : "Cheaper", better_value: original ? null : true, price_confirmed: price === null ? null : true,
  });
  return {
    item_id: itemId, created_at: createdAt, language: "en", cut_short: false,
    result: {
      options: [
        option("Original TV", true, 7670, "shopA"),
        option("Alt A", false, 6900, "shopB"),
        option("Alt B", false, 7100, "shopD"),
        option("Alt C", false, 7400, "shopC"),
        option("No price TV", false, null, "shopE"),
      ],
      shortfall_note: null, recommended_index: 1, recommendation: "Buy Alt A.",
    },
  };
}
const nowText = () => { const d = new Date(); const p = (n) => String(n).padStart(2, "0"); return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + " " + p(d.getHours()) + ":" + p(d.getMinutes()); };

const BOUGHT_INDEX = 3;   // "Alt C" is bought on item c
const HIDDEN_INDEX = 2;   // "Alt B" is hidden on item d

async function seed() {
  const body = (name, budget) => ({ name, link: "https://example.com/p", budget, requirements: "OLED", priority: "High", timeline: "ASAP" });
  const make = async (name, budget) => {
    const r = await api("POST", "/api/wishlist", body(name, budget));
    const id = r.id || (r.item && r.item.id);
    if (!id) throw new Error("POST /api/wishlist gave no id: " + JSON.stringify(r));
    return id;
  };
  const ids = {
    a: await make("Item without report", 5000),
    b: await make("Item with fresh report", 10000),
    c: await make("Item bought alternative", 8000),
    d: await make("Item hidden option", 9000),
  };
  writeFileSync(REPORTS_PATH, JSON.stringify({ version: 1, reports: {
    [ids.b]: reportFor(ids.b, nowText()),
    [ids.c]: reportFor(ids.c, "2020-01-01 10:00"),
    [ids.d]: reportFor(ids.d, nowText()),
  } }));
  await api("POST", "/api/wishlist/" + ids.c + "/purchase",
    { store_name: "shopC", price: 7400, purchased_on: "2025-01-15", option_index: BOUGHT_INDEX });
  await api("POST", "/api/wishlist/" + ids.d + "/options/" + HIDDEN_INDEX + "/hide", {});
  // What was stored must be the exact alternative.
  const purchases = await api("GET", "/api/purchases");
  const record = (purchases.records || []).find((r) => r.item_id === ids.c);
  if (!record) report("seed: purchase record not found");
  else {
    if (record.product_name !== "Alt C") report("seed: purchase stores product_name " + record.product_name + " (wanted Alt C)");
    if (record.store_name !== "shopC") report("seed: purchase stores store " + record.store_name);
    if (record.product_link !== "https://example.com/shopC") report("seed: purchase stores link " + record.product_link);
    if (record.option_index !== BOUGHT_INDEX) report("seed: purchase stores option_index " + record.option_index);
    if (record.price !== 7400) report("seed: purchase stores price " + record.price);
  }
  return ids;
}

// ----- checks on the item page -----
function checkActionRow(label, row, texts, purchased) {
  const want = [];
  if (!purchased) want.push(texts.btn_mark_purchased);
  want.push(texts.item_ask_assistant, texts.btn_edit, texts.btn_remove);
  const got = [...row.children].map((c) => c.textContent.trim());
  if (JSON.stringify(got) !== JSON.stringify(want)) report(label + ": action row is " + JSON.stringify(got) + ", wanted " + JSON.stringify(want));
}

function checkItemPage(label, container, texts, kind) {
  if (container.querySelector(".item-actions")) report(label + ": old bottom action block (.item-actions) is still there");
  const cards = [...container.querySelectorAll("article.option-card")];
  const purchased = kind === "bought";
  if (kind === "none") {
    const rows = container.querySelectorAll(".action-row");
    if (rows.length !== 1 || !rows[0].closest(".item-header")) report(label + ": no-report item needs one action row in the header, found " + rows.length);
    else checkActionRow(label + " header", rows[0], texts, false);
    if (cards.length) report(label + ": cards shown without a report");
    return;
  }
  const wanted = kind === "hidden" ? 4 : 5;
  if (cards.length !== wanted) report(label + ": expected " + wanted + " option cards, got " + cards.length);
  if (container.querySelectorAll(".action-row").length !== cards.length) report(label + ": action rows (" + container.querySelectorAll(".action-row").length + ") do not match cards (" + cards.length + ")");
  for (const card of cards) {
    const name = (card.querySelector("h3") || {}).textContent || "?";
    const where = label + " card '" + name + "'";
    const row = card.querySelector(".action-row");
    if (!row || card.firstElementChild !== row) { report(where + ": action row is not at the top"); continue; }
    checkActionRow(where, row, texts, purchased);
    const store = [...card.querySelectorAll("a")].find((a) => a.textContent.trim() === texts.btn_open_store);
    if (!store) report(where + ": no 'Open in store' link");
    const toggle = card.querySelector("button[aria-controls]");
    if (!toggle) report(where + ": no details toggle");
    else if (![texts.btn_show_details, texts.btn_hide_details].includes(toggle.textContent.trim())) report(where + ": details toggle text '" + toggle.textContent + "'");
    const chip = [...card.querySelectorAll(".chip")].some((c) => c.textContent.includes(texts.item_purchased_badge));
    const shouldHaveChip = purchased && name === "Alt C";
    if (chip !== shouldHaveChip) report(where + ": purchased chip " + (chip ? "shown" : "missing"));
  }
  const text = container.textContent;
  if (purchased) {
    const prefix = texts.item_bought_line.split("{name}")[0] + "Alt C";
    if (!text.includes(prefix)) report(label + ": bought product line with 'Alt C' missing (looked for " + JSON.stringify(prefix) + ")");
    if (text.includes(texts.item_bought_line.split("{name}")[0] + "Original TV")) report(label + ": bought line shows the original product");
  }
  const note = container.querySelector(".hidden-note");
  if (kind === "hidden") {
    if (cards.some((c) => c.querySelector("h3").textContent === "Alt B")) report(label + ": hidden option 'Alt B' is still shown");
    if (!note) report(label + ": hidden note missing");
    else {
      if (!note.textContent.includes(fill(texts.item_hidden_note, { count: 1 }))) report(label + ": hidden note text '" + note.textContent + "'");
      if (![...note.querySelectorAll("button")].some((b) => b.textContent.trim() === texts.btn_show_hidden)) report(label + ": show-hidden button missing");
    }
  } else if (note) {
    report(label + ": hidden note shown but nothing is hidden");
  }
}

// ----- empty home (before any item exists) -----
async function emptyHome(lang, theme, texts, rawKeys) {
  const name = lang + "/" + theme + " #/home (empty)";
  makeBrowser("#/home", theme);
  const i18n = await importStatic("i18n.js");
  await i18n.loadTexts(lang);
  const view = await importStatic("views/home.js");
  const container = document.createElement("main");
  document.body.appendChild(container);
  try {
    await view.render(container, { id: null, query: new URLSearchParams("") });
    await settle(container);
    checkText(name, container.textContent, rawKeys);
    const svg = container.querySelector(".empty-state svg");
    if (!svg) report(name + ": no logo in the welcome state");
    else {
      if (svg.getAttribute("width") !== "64" || svg.getAttribute("height") !== "64") report(name + ": welcome logo is " + svg.getAttribute("width") + "x" + svg.getAttribute("height") + ", wanted 64");
      if (!svg.getAttribute("aria-label") && !svg.getAttribute("aria-hidden")) report(name + ": welcome logo has no accessible name");
    }
    if (!container.textContent.includes(texts.welcome_title)) report(name + ": welcome title missing");
    console.log("ok   " + name + (svg ? " (logo " + svg.getAttribute("width") + "px)" : ""));
  } catch (error) {
    report(name + ": render threw " + (error && error.stack ? error.stack.split("\n").slice(0, 3).join(" | ") : error));
  }
}

// ----- all screens for one language and theme -----
let aboutChecked = false;
async function runScreens(lang, theme, ids, texts, rawKeys) {
  makeBrowser("#/home", theme);
  const i18n = await importStatic("i18n.js");
  await i18n.loadTexts(lang);
  const aboutText = "Alt A (shopB)";

  const routes = [
    ["home", "views/home.js", null, "", { has: ["Alt C"] }],
    ["wishlist", "views/wishlist.js", null, "", { has: ["Alt C"] }],
    ["watch", "views/watch.js", null, "", {}],
    ["purchases", "views/purchases.js", null, "", { has: ["Alt C"] }],
    ["assistant", "views/assistant.js", null, "", {}],
    ["assistant?item", "views/assistant.js", null, "item=" + ids.b, {}],
    ["assistant?about", "views/assistant.js", null, "item=" + ids.b + "&about=" + encodeURIComponent(aboutText), { about: aboutText }],
    ["add", "views/add.js", null, "", {}],
    ["item/no-report", "views/item.js", ids.a, "", { item: "none" }],
    ["item/report", "views/item.js", ids.b, "", { item: "report" }],
    ["item/bought", "views/item.js", ids.c, "", { item: "bought" }],
    ["item/hidden", "views/item.js", ids.d, "", { item: "hidden" }],
    ["item/missing", "views/item.js", "does-not-exist", "", {}],
  ];
  for (const [label, file, id, query, expect] of routes) {
    const name = lang + "/" + theme + " #/" + label;
    makeBrowser("#/" + label, theme);
    const view = await importStatic(file);
    const container = document.createElement("main");
    document.body.appendChild(container);
    try {
      const cleanup = await view.render(container, { id, query: new URLSearchParams(query) });
      await settle(container);
      checkText(name, container.textContent, rawKeys);
      for (const needle of expect.has || []) {
        if (!container.textContent.includes(needle)) report(name + ": '" + needle + "' not shown");
      }
      if (expect.item) checkItemPage(name, container, texts, expect.item);
      if (expect.about && !aboutChecked) {
        aboutChecked = true; // the assistant fills its box only once per item and text
        const field = container.querySelector("textarea, input[type=text], input:not([type])");
        if (!field || !field.value.includes(expect.about)) report(name + ": ?about= did not fill the input (value " + JSON.stringify(field && field.value) + ")");
      }
      if (document.documentElement.dataset.theme !== theme) report(name + ": theme attribute changed");
      if (process.env.SHOW_TEXT) console.log("     " + JSON.stringify(container.textContent.slice(0, 400)));
      if (typeof cleanup === "function") cleanup();
      console.log("ok   " + name + " (" + container.textContent.trim().length + " characters)");
    } catch (error) {
      report(name + ": render threw " + (error && error.stack ? error.stack.split("\n").slice(0, 3).join(" | ") : error));
    }
  }
}

// ----- receipts: Purchases, Item and Home with no receipt, a receipt and a missing file -----
const RECEIPTS_DIR = path.join(path.dirname(REPORTS_PATH), "receipts");
if (!RECEIPTS_DIR.startsWith("/tmp/")) { console.error("Receipts folder must be in /tmp"); process.exit(2); }
// A real 1x1 PNG and a minimal PDF.
const PNG_BYTES = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
const PDF_BYTES = Buffer.from("%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n");

async function putReceipt(id, bytes, mime, name) {
  const res = await realFetch(BASE_URL + "/api/purchases/" + id + "/receipt", {
    method: "PUT", headers: { "Content-Type": mime, "X-Receipt-Filename": encodeURIComponent(name) }, body: bytes,
  });
  if (!res.ok) throw new Error("PUT receipt -> " + res.status + " " + await res.text());
}
async function dropReceipt(id) {
  const res = await realFetch(BASE_URL + "/api/purchases/" + id + "/receipt", { method: "DELETE" });
  if (!res.ok && res.status !== 404) throw new Error("DELETE receipt -> " + res.status);
}
function removeStoredFiles() {
  for (const f of readdirSync(RECEIPTS_DIR)) unlinkSync(path.join(RECEIPTS_DIR, f));
}

const receiptChips = (scope, texts) => [...scope.querySelectorAll(".chip")].filter((c) =>
  c.textContent.includes(texts.receipt_saved) || c.textContent.includes(texts.receipt_missing_badge));
const buttonTexts = (scope) => [...scope.querySelectorAll("button, a.btn")].map((b) => b.textContent.trim());

// state: "none" | "saved" | "missing". scope = the card, the item page or the Home row.
function checkReceiptState(label, scope, texts, state, id, name, panelWanted) {
  const chips = receiptChips(scope, texts);
  const labels = buttonTexts(scope);
  const has = (text) => labels.includes(text);
  const home = !panelWanted;
  if (state === "none") {
    if (chips.length) report(label + ": a receipt badge is shown without a receipt");
    if (home) {
      const link = [...scope.querySelectorAll("a")].find((a) => a.textContent.trim() === texts.home_add_receipt);
      if (!link) report(label + ": Home 'Add receipt' link missing");
      else if (link.getAttribute("href") !== "#/purchases?receipt=" + id) report(label + ": Home link href is " + link.getAttribute("href"));
    } else {
      if (!has(texts.btn_add_receipt)) report(label + ": 'Add receipt' control missing");
      if (has(texts.btn_view_receipt) || has(texts.btn_delete_receipt)) report(label + ": view or delete shown without a receipt");
    }
    return;
  }
  if (state === "saved") {
    if (chips.length !== 1 || !chips[0].textContent.includes(texts.receipt_saved) || !/[✓]/.test(chips[0].textContent)) {
      report(label + ": 'Receipt saved' badge with icon and word missing (" + JSON.stringify(chips.map((c) => c.textContent)) + ")");
    }
    if (home) {
      if (has(texts.home_add_receipt)) report(label + ": Home still shows 'Add receipt' with a receipt");
      return;
    }
    if (!scope.textContent.includes(name)) report(label + ": original file name '" + name + "' not shown as text");
    const view = [...scope.querySelectorAll("a")].find((a) => a.textContent.trim() === texts.btn_view_receipt);
    const down = [...scope.querySelectorAll("a")].find((a) => a.textContent.trim() === texts.btn_download_receipt);
    if (!view) report(label + ": View link missing");
    else {
      if (view.getAttribute("target") !== "_blank") report(label + ": View link target is " + view.getAttribute("target"));
      const rel = (view.getAttribute("rel") || "").split(/\s+/);
      if (!rel.includes("noopener") || !rel.includes("noreferrer")) report(label + ": View link rel is " + view.getAttribute("rel"));
      if (view.getAttribute("href") !== "/api/purchases/" + id + "/receipt") report(label + ": View href is " + view.getAttribute("href"));
    }
    if (!down) report(label + ": Download link missing");
    else {
      if (!down.hasAttribute("download")) report(label + ": Download link has no download attribute");
      if (!(down.getAttribute("href") || "").endsWith("?download=1")) report(label + ": Download href is " + down.getAttribute("href"));
    }
    if (!has(texts.btn_replace_receipt)) report(label + ": Replace control missing");
    if (!has(texts.btn_delete_receipt)) report(label + ": Delete control missing");
    return;
  }
  // missing
  if (chips.length !== 1 || !chips[0].textContent.includes(texts.receipt_missing_badge)) report(label + ": missing-file badge not shown");
  if (home) return;
  if (!has(texts.btn_add_receipt_again)) report(label + ": 'Add receipt again' missing");
  if (has(texts.btn_view_receipt) || has(texts.btn_download_receipt)) report(label + ": view or download shown for a missing file");
  if (!scope.textContent.includes(texts.receipt_missing_text)) report(label + ": missing-file text not shown");
}

async function drawScreen(lang, theme, file, id, query, hash) {
  makeBrowser(hash, theme);
  const view = await importStatic(file);
  const container = document.createElement("main");
  document.body.appendChild(container);
  const cleanup = await view.render(container, { id, query: new URLSearchParams(query) });
  await settle(container);
  return { container, cleanup };
}

async function receiptScreens(lang, theme, ids, texts, rawKeys, state, recId, name) {
  const tag = lang + "/" + theme + " receipt:" + state;
  // Purchases
  let { container, cleanup } = await drawScreen(lang, theme, "views/purchases.js", null, "", "#/purchases");
  checkText(tag + " #/purchases", container.textContent, rawKeys);
  const li = [...container.querySelectorAll("li")].find((x) => x.querySelector("h3") && x.querySelector("h3").textContent === "Alt C");
  if (!li) report(tag + " #/purchases: purchase card missing");
  else checkReceiptState(tag + " #/purchases", li, texts, state, recId, name, true);
  if (typeof cleanup === "function") cleanup();
  // Item page
  ({ container, cleanup } = await drawScreen(lang, theme, "views/item.js", ids.c, "", "#/item/" + ids.c));
  checkText(tag + " #/item/bought", container.textContent, rawKeys);
  const panel = container.querySelector(".receipt-panel");
  if (!panel) report(tag + " #/item/bought: receipt panel missing");
  else checkReceiptState(tag + " #/item/bought", container, texts, state, recId, name, true);
  if (typeof cleanup === "function") cleanup();
  // Home
  ({ container, cleanup } = await drawScreen(lang, theme, "views/home.js", null, "", "#/home"));
  checkText(tag + " #/home", container.textContent, rawKeys);
  const row = [...container.querySelectorAll("li.card")].find((x) => x.querySelector("h3") && x.querySelector("h3").textContent === "Alt C");
  if (!row) report(tag + " #/home: purchase row missing");
  else checkReceiptState(tag + " #/home", row, texts, state, recId, name, false);
  if (typeof cleanup === "function") cleanup();
  console.log("ok   " + tag + " (Purchases, Item, Home)");
}

async function receiptPrompt(lang, theme, texts, rawKeys, recId) {
  const tag = lang + "/" + theme + " receipt prompt";
  let { container } = await drawScreen(lang, theme, "views/purchases.js", null, "receipt=" + recId, "#/purchases?receipt=" + recId);
  checkText(tag, container.textContent, rawKeys);
  const title = [...container.querySelectorAll("h2")].find((h) => h.textContent === texts.receipt_add_prompt_title);
  if (!title) return report(tag + ": 'Add your receipt?' card missing");
  const card = title.closest(".card");
  if (!card.textContent.includes(texts.receipt_add_prompt_text)) report(tag + ": prompt text missing");
  if (!card.textContent.includes("Alt C")) report(tag + ": prompt does not name the product");
  if (![...card.querySelectorAll("button")].some((b) => b.textContent.trim() === texts.btn_add_receipt)) report(tag + ": prompt has no 'Add receipt' control");
  const notNow = [...card.querySelectorAll("button")].find((b) => b.textContent.trim() === texts.btn_not_now);
  if (!notNow) return report(tag + ": 'Not now' missing");
  notNow.click();
  if (location.hash !== "#/purchases") report(tag + ": 'Not now' left hash " + location.hash);
  // A wrong id shows no card.
  ({ container } = await drawScreen(lang, theme, "views/purchases.js", null, "receipt=nope", "#/purchases?receipt=nope"));
  if ([...container.querySelectorAll("h2")].some((h) => h.textContent === texts.receipt_add_prompt_title)) report(tag + ": card shown for an unknown id");
  console.log("ok   " + tag);
}

let routesChecked = false;
async function receiptRoutes(recId) {
  const url = BASE_URL + "/api/purchases/" + recId + "/receipt";
  const get = (suffix, init) => realFetch(url + suffix, init);
  const cases = [
    ["png", PNG_BYTES, "image/png", "shop receipt.png"],
    ["pdf", PDF_BYTES, "application/pdf", "kvittering æøå.pdf"],
  ];
  for (const [kind, bytes, mime, name] of cases) {
    await putReceipt(recId, bytes, mime, name);
    const inline = await get("");
    const down = await get("?download=1");
    const body = Buffer.from(await inline.arrayBuffer());
    if (inline.status !== 200) report("routes " + kind + ": inline status " + inline.status);
    if (inline.headers.get("content-type") !== mime) report("routes " + kind + ": content-type " + inline.headers.get("content-type"));
    if (!(inline.headers.get("content-disposition") || "").startsWith("inline;")) report("routes " + kind + ": inline disposition " + inline.headers.get("content-disposition"));
    if (inline.headers.get("x-content-type-options") !== "nosniff") report("routes " + kind + ": nosniff missing (inline)");
    if (!body.equals(bytes)) report("routes " + kind + ": downloaded bytes differ");
    if (kind === "png" && !(inline.headers.get("content-security-policy") || "").includes("default-src 'none'")) report("routes png: CSP missing");
    if (down.status !== 200) report("routes " + kind + ": download status " + down.status);
    if (!(down.headers.get("content-disposition") || "").startsWith("attachment;")) report("routes " + kind + ": attachment disposition " + down.headers.get("content-disposition"));
    if (down.headers.get("x-content-type-options") !== "nosniff") report("routes " + kind + ": nosniff missing (attachment)");
    await down.arrayBuffer();
  }
  // Wrong content is refused, whatever the name says.
  const bad = await realFetch(url, { method: "PUT", headers: { "Content-Type": "image/png", "X-Receipt-Filename": "x.png" }, body: "<html><script>1</script></html>" });
  if (bad.status !== 415) report("routes: HTML renamed .png gave " + bad.status + " (wanted 415)");
  const foreign = await realFetch(url, { method: "DELETE", headers: { Origin: "http://evil.example" } });
  if (foreign.status !== 403) report("routes: foreign Origin gave " + foreign.status + " (wanted 403)");
  removeStoredFiles();
  const gone = await get("");
  const goneBody = await gone.json().catch(() => ({}));
  if (gone.status !== 404) report("routes: missing file status " + gone.status);
  if (JSON.stringify(goneBody).includes("stored_name")) report("routes: error body leaks stored_name");
  await dropReceipt(recId);
  const none = await get("");
  if (none.status !== 404) report("routes: no receipt status " + none.status);
  await none.arrayBuffer();
  console.log("ok   receipt routes (inline, attachment, nosniff, 415, 403, 404)");
}

async function receiptPhase(lang, theme, ids, texts, rawKeys) {
  try {
    const purchases = await api("GET", "/api/purchases");
    const recId = (purchases.records.find((r) => r.item_id === ids.c) || {}).id;
    if (!recId) return report("receipts: purchase record not found");
    await dropReceipt(recId);
    if (!routesChecked) { routesChecked = true; await receiptRoutes(recId); }
    await receiptScreens(lang, theme, ids, texts, rawKeys, "none", recId, "");
    await receiptPrompt(lang, theme, texts, rawKeys, recId);
    const names = { png: "kjøp-bilde.png", pdf: "kvittering-" + lang + ".pdf" };
    await putReceipt(recId, PNG_BYTES, "image/png", names.png);
    await receiptScreens(lang, theme, ids, texts, rawKeys, "saved", recId, names.png);
    await putReceipt(recId, PDF_BYTES, "application/pdf", names.pdf); // replace
    await receiptScreens(lang, theme, ids, texts, rawKeys, "saved", recId, names.pdf);
    removeStoredFiles();
    await receiptScreens(lang, theme, ids, texts, rawKeys, "missing", recId, names.pdf);
    await dropReceipt(recId);
  } catch (error) {
    report("receipts " + lang + "/" + theme + ": threw " + (error && error.stack ? error.stack.split("\n").slice(0, 3).join(" | ") : error));
  }
}

// ----- the real app.js frame: header and nav -----
let frameRun = 0;
async function frameCheck(lang, theme, texts, rawKeys) {
  const name = "frame " + lang + "/" + theme;
  makeBrowser("#/home", theme);
  await importStatic("app.js?run=" + (++frameRun)); // a new copy for every fake browser
  await new Promise((r) => setTimeout(r, 800));
  const byId = (id) => document.getElementById(id);
  if (document.title !== "Vivi") report(name + ": title is " + document.title);
  if (byId("app-name").textContent !== "Vivi") report(name + ": brand name is '" + byId("app-name").textContent + "'");
  if (byId("app-subtitle").textContent !== texts.app_subtitle) report(name + ": subtitle is '" + byId("app-subtitle").textContent + "', wanted '" + texts.app_subtitle + "'");
  const logo = byId("brand-logo");
  if (!logo || logo.tagName.toLowerCase() !== "svg") report(name + ": header logo is not an inline svg");
  else {
    if (logo.getAttribute("role") !== "img") report(name + ": header logo has no role=img");
    if (logo.getAttribute("aria-label") !== texts.logo_label) report(name + ": header logo aria-label is '" + logo.getAttribute("aria-label") + "'");
  }
  const toggle = byId("theme-toggle");
  if (!toggle) report(name + ": no theme toggle");
  else {
    if (toggle.getAttribute("aria-pressed") !== String(theme === "dark")) report(name + ": theme toggle aria-pressed is " + toggle.getAttribute("aria-pressed"));
    if (!toggle.getAttribute("aria-label")) report(name + ": theme toggle has no label");
    if (toggle.getAttribute("aria-label") !== texts[theme === "dark" ? "theme_to_light" : "theme_to_dark"]) report(name + ": theme toggle label '" + toggle.getAttribute("aria-label") + "'");
  }
  const nav = byId("nav");
  const links = nav.querySelectorAll(".nav-list a");
  if (links.length !== 5) report(name + ": expected 5 nav tabs, got " + links.length);
  const kids = [...nav.children];
  if (kids.length !== 2 || !kids[0].classList.contains("nav-list") || kids[1].id !== "lang-switch") report(name + ": nav must be the tab list followed by #lang-switch");
  const buttons = [...nav.querySelectorAll("#lang-switch button")];
  if (JSON.stringify(buttons.map((b) => b.textContent)) !== JSON.stringify(["EN", "NO"])) report(name + ": language buttons are " + JSON.stringify(buttons.map((b) => b.textContent)));
  for (const b of buttons) {
    if (b.getAttribute("aria-pressed") !== String(b.dataset.lang === lang)) report(name + ": " + b.textContent + " aria-pressed is " + b.getAttribute("aria-pressed"));
  }
  if (document.querySelector("header #lang-switch")) report(name + ": language buttons are still in the header");
  checkText(name, document.getElementById("view").textContent, rawKeys);
  console.log("ok   " + name + " (" + links.length + " tabs, EN/NO, logo, toggle pressed=" + (toggle && toggle.getAttribute("aria-pressed")) + ")");
}

try {
  const lang = async (code) => {
    await api("PUT", "/api/language", { language: code });
    const texts = await api("GET", "/api/texts?lang=" + code);
    return { texts, rawKeys: Object.keys(texts).filter((k) => k.includes("_") && k.length > 5) };
  };
  // 1. Empty data folder: the welcome state.
  for (const code of LANGS) {
    const { texts, rawKeys } = await lang(code);
    for (const theme of THEMES) await emptyHome(code, theme, texts, rawKeys);
  }
  // 2. Filled data folder: every screen.
  const ids = await seed();
  for (const code of LANGS) {
    const { texts, rawKeys } = await lang(code);
    for (const theme of THEMES) {
      await runScreens(code, theme, ids, texts, rawKeys);
      await receiptPhase(code, theme, ids, texts, rawKeys);
      await frameCheck(code, theme, texts, rawKeys);
    }
  }
  await api("PUT", "/api/language", { language: "en" });
} catch (error) {
  report("setup failed: " + (error && error.stack ? error.stack : error));
}
console.log(problems.length ? problems.length + " problem(s)" : "ALL OK");
process.exit(problems.length ? 1 : 0);
