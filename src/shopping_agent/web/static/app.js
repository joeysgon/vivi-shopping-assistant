// app.js - the frame of the app: hash router, nav bar (tabs + language buttons below them), research banner.
//
// ROUTES (location.hash):  #/home (default)  #/wishlist  #/watch  #/purchases
//                          #/assistant (optional ?item=<id>)  #/add  #/item/<id>
//
// VIEW CONTRACT: a view lives in /views/<name>.js and exports
//     export async function render(container, params)   // params = {id, query: URLSearchParams}
// It may return a cleanup function; the frame calls it before the next view is drawn.
// Views import helpers from /dom.js /api.js /i18n.js /components.js only (nothing from app.js).
//
// LANGUAGE SWITCH: the EN/NO buttons are built inside the nav by drawNav. The frame calls render() again with the same params.
// Views with forms must keep their values in module-level state keyed by route
// (for example a Map keyed by location.hash) and redraw from that state, so nothing typed is lost.
//
// EVENTS on window:  "route-changed" (sent after each screen is drawn),
//                    "language-changed" (sent by i18n.js),
//                    "research-started" (sent by item/add views right after POST research succeeds).
import { el, clear } from "/dom.js";
import { apiGet } from "/api.js";
import { initI18n, setLang, getLang, t } from "/i18n.js";
import { initThemeToggle, refreshThemeToggle } from "/theme.js";
import { loadingBox, errorBox, emptyState } from "/components.js";

const VIEW_FILES = {
  home: "home", add: "add", wishlist: "wishlist", item: "item",
  purchases: "purchases", watch: "watch", assistant: "assistant",
};

// Nav tabs, in order. Icons are simple unicode symbols; the word is always shown too.
const TABS = [
  { route: "home", key: "tab_home", icon: "\u2302" },
  { route: "wishlist", key: "tab_wishlist", icon: "\u2606" },
  { route: "watch", key: "tab_watch", icon: "\u25CE" },
  { route: "purchases", key: "tab_purchases", icon: "\u2630" },
  { route: "assistant", key: "tab_assistant", icon: "\u2709" },
];

const view = document.getElementById("view");
const nav = document.getElementById("nav");
const banner = document.getElementById("research-banner");

let cleanup = null;
let renderToken = 0;

// ---------- routing ----------

function parseHash() {
  const raw = (location.hash || "").replace(/^#\/?/, "");
  const [path, queryText = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  const name = parts[0] || "home";
  const id = parts[1] ? decodeURIComponent(parts[1]) : null;
  return { name: VIEW_FILES[name] ? name : "home", id, query: new URLSearchParams(queryText) };
}

export function navigate(hash) {
  const target = hash.startsWith("#") ? hash : "#" + hash;
  if (location.hash === target) renderCurrent(true);
  else location.hash = target; // the hashchange event draws the screen
}

async function loadView(name) {
  const url = "/views/" + VIEW_FILES[name] + ".js";
  try {
    return await import(url);
  } catch (e) {
    // A missing file means "not built yet"; a broken file is a real error.
    let missing = false;
    try {
      const head = await fetch(url, { method: "HEAD" });
      missing = head.status === 404;
    } catch (e2) {
      missing = false;
    }
    if (missing) return null;
    throw e;
  }
}

async function renderCurrent(moveFocus) {
  const token = ++renderToken;
  const route = parseHash();
  if (cleanup) {
    try { cleanup(); } catch (e) { /* ignore errors in cleanup */ }
    cleanup = null;
  }
  drawNav(route.name);
  clear(view);
  view.appendChild(loadingBox());
  try {
    const module = await loadView(route.name);
    if (token !== renderToken) return;
    const container = el("div", { class: "view-content" });
    if (!module || typeof module.render !== "function") {
      container.appendChild(emptyState(t("screen_not_ready"), ""));
      clear(view);
      view.appendChild(container);
    } else {
      clear(view);
      view.appendChild(container);
      const result = await module.render(container, { id: route.id, query: route.query });
      if (token !== renderToken) {
        if (typeof result === "function") result();
        return;
      }
      if (typeof result === "function") cleanup = result;
    }
  } catch (error) {
    if (token !== renderToken) return;
    clear(view);
    view.appendChild(errorBox(error, () => renderCurrent(false)));
  }
  if (moveFocus) view.focus({ preventScroll: false });
  window.dispatchEvent(new CustomEvent("route-changed", { detail: route }));
}

// ---------- nav bar and header ----------

function drawNav(current) {
  clear(nav);
  nav.setAttribute("aria-label", t("nav_main_label"));
  const list = el("ul", { class: "nav-list" });
  for (const tab of TABS) {
    const active = tab.route === current || (current === "item" && tab.route === "wishlist")
      || (current === "add" && tab.route === "wishlist");
    const link = el("a", {
      class: "nav-link" + (active ? " is-current" : ""),
      attrs: { href: "#/" + tab.route },
    }, el("span", { class: "nav-icon", text: tab.icon, attrs: { "aria-hidden": "true" } }),
    el("span", { class: "nav-word", text: t(tab.key) }));
    if (active) link.setAttribute("aria-current", "page");
    list.appendChild(el("li", {}, link));
  }
  nav.appendChild(list);
  nav.appendChild(buildLangSwitch()); // the language buttons sit below the tab list
}

// Builds the EN / NO buttons. drawNav clears the nav on every route change, so this runs each time.
function buildLangSwitch() {
  const group = el("div", {
    class: "lang-switch", attrs: { id: "lang-switch", role: "group", "aria-label": t("language_switch") },
  });
  const langs = [["en", "EN", "lang_en"], ["no", "NO", "lang_no"]];
  for (const [code, label, key] of langs) {
    group.appendChild(el("button", {
      text: label,
      attrs: {
        type: "button", id: "lang-" + code, "data-lang": code,
        "aria-label": t(key), "aria-pressed": String(code === getLang()),
      },
      on: { click: () => switchLanguage(code) },
    }));
  }
  return group;
}

function drawHeader() {
  document.title = t("app_title");
  document.getElementById("app-name").textContent = t("app_title");
  document.getElementById("app-subtitle").textContent = t("app_subtitle");
  document.getElementById("brand-logo").setAttribute("aria-label", t("logo_label"));
  document.getElementById("skip-link").textContent = t("skip_to_content");
  refreshThemeToggle(); // the label of the theme button follows the language
  // The language buttons live in the nav; they may not exist yet at the first call.
  const group = nav.querySelector("#lang-switch");
  if (group) {
    group.setAttribute("aria-label", t("language_switch"));
    for (const button of group.querySelectorAll("button")) {
      button.setAttribute("aria-label", t(button.dataset.lang === "no" ? "lang_no" : "lang_en"));
      button.setAttribute("aria-pressed", String(button.dataset.lang === getLang()));
    }
  }
}

async function switchLanguage(lang) {
  if (lang === getLang()) return;
  try {
    await setLang(lang);
  } catch (error) {
    clear(view);
    view.appendChild(errorBox(error, () => renderCurrent(false)));
    return;
  }
  drawHeader();
  drawBanner();
  renderCurrent(false); // same params; form views redraw from their saved state
}

// ---------- research banner ----------

let pollTimer = null;
let bannerStatus = null; // last status shown, or null when hidden

function stopPolling() {
  if (pollTimer !== null) {
    clearTimeout(pollTimer);
    pollTimer = null;
  }
}

function hideBanner() {
  bannerStatus = null;
  banner.hidden = true;
  clear(banner);
}

function drawBanner() {
  clear(banner);
  const s = bannerStatus;
  if (!s) {
    banner.hidden = true;
    return;
  }
  const name = s.item_name || "";
  const link = s.item_id ? "#/item/" + encodeURIComponent(s.item_id) : "#/home";
  const parts = [];
  if (s.state === "running") {
    parts.push(el("a", { class: "banner-link", text: t("research_banner_running", { name }), attrs: { href: link } }));
    const lines = s.progress_lines || [];
    if (lines.length) parts.push(el("span", { class: "banner-progress", text: lines[lines.length - 1] }));
  } else if (s.state === "done") {
    parts.push(el("span", { text: t("research_banner_done", { name }) }));
    parts.push(el("a", { class: "banner-link", text: t("banner_see_result"), attrs: { href: link } }));
  } else if (s.state === "failed") {
    parts.push(el("span", { text: t("research_banner_failed", { name }) }));
    if (s.error) parts.push(el("span", { class: "banner-progress", text: s.error }));
  }
  if (s.state !== "running") {
    parts.push(el("button", {
      class: "btn btn-secondary banner-dismiss", text: t("btn_dismiss"),
      attrs: { type: "button" }, on: { click: hideBanner },
    }));
  }
  banner.appendChild(el("div", { class: "banner-row" }, parts));
  banner.hidden = false;
}

async function pollOnce(showFinished) {
  let status;
  try {
    status = await apiGet("/api/research/status");
  } catch (e) {
    stopPolling();
    return; // the banner is not essential; stay quiet when the server is away
  }
  if (status.state === "running") {
    bannerStatus = status;
    drawBanner();
    pollTimer = setTimeout(() => pollOnce(true), 2000);
    return;
  }
  stopPolling();
  if (showFinished && (status.state === "done" || status.state === "failed")) {
    bannerStatus = status;
    drawBanner();
  }
}

function startPolling() {
  stopPolling();
  pollOnce(true);
}

// ---------- start ----------

async function start() {
  await initI18n();
  initThemeToggle(document.getElementById("theme-toggle"));
  drawHeader();
  window.addEventListener("hashchange", () => renderCurrent(true));
  window.addEventListener("research-started", startPolling);
  if (!location.hash) history.replaceState(null, "", "#/home");
  await renderCurrent(false);
  pollOnce(false); // a job may already be running; do not show old finished jobs
}

start();
