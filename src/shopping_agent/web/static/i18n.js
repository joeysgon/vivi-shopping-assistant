// i18n.js - texts in English and Norwegian.
// Views call t("key", {name: "x"}). Missing keys return the key itself.
// After a language switch a "language-changed" event is sent on window.

let texts = {};
let lang = "en";

export async function loadTexts(newLang) {
  const response = await fetch("/api/texts?lang=" + encodeURIComponent(newLang));
  if (!response.ok) throw new Error("texts " + response.status);
  texts = await response.json();
  lang = newLang;
}

export function t(key, values = {}) {
  const raw = Object.prototype.hasOwnProperty.call(texts, key) ? texts[key] : key;
  return String(raw).replace(/\{(\w+)\}/g, (match, name) =>
    values && values[name] !== undefined && values[name] !== null ? String(values[name]) : match);
}

export function getLang() {
  return lang;
}

export async function setLang(newLang) {
  const response = await fetch("/api/language", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ language: newLang }),
  });
  if (!response.ok) throw new Error("language " + response.status);
  await loadTexts(newLang);
  document.documentElement.lang = newLang;
  window.dispatchEvent(new CustomEvent("language-changed", { detail: { lang: newLang } }));
}

export async function initI18n() {
  let current = "en";
  try {
    const response = await fetch("/api/language");
    if (response.ok) current = (await response.json()).language || "en";
  } catch (e) {
    // server not reachable: fall back to English texts below
  }
  try {
    await loadTexts(current);
  } catch (e) {
    texts = {};
    lang = current;
  }
  document.documentElement.lang = lang;
}

// "7 670 kr" (whole kroner) or "7 670,50 kr" when there are øre.
export function formatKr(number) {
  const n = Number(number);
  if (!Number.isFinite(n)) return "";
  const whole = Math.abs(n - Math.round(n)) < 0.005;
  const fixed = whole ? String(Math.round(Math.abs(n))) : Math.abs(n).toFixed(2);
  const [intPart, dec] = fixed.split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
  return (n < 0 ? "-" : "") + grouped + (dec ? "," + dec : "") + "\u00a0kr";
}

// File size for people: "820 KB" (whole KB, at least 1) or "1.2 MB" ("1,2 MB" in Norwegian).
export function formatSize(bytes) {
  const n = Math.max(0, Number(bytes) || 0);
  if (n < 1024 * 1024) return Math.max(1, Math.round(n / 1024)) + " KB";
  const mb = (n / (1024 * 1024)).toFixed(1);
  return (getLang() === "no" ? mb.replace(".", ",") : mb) + " MB";
}

export function priorityWord(value) {
  return t("priority_" + value);
}

export function timelineWord(value) {
  return t("timeline_" + value);
}
