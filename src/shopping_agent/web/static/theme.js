// theme.js - light / dark theme. The choice is saved in localStorage under "vivi-theme".
// Nothing saved (or a bad value) means: follow the system setting.
import { el, clear } from "/dom.js";
import { t } from "/i18n.js";

const KEY = "vivi-theme";
let currentButton = null;

// Pure rule: "light" or "dark" saved wins, anything else follows the system.
export function resolveTheme(saved, systemDark) {
  if (saved === "light" || saved === "dark") return saved;
  return systemDark ? "dark" : "light";
}

export function getTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

// Sets the theme. When remember is true the choice is saved; a blocked storage is ignored.
export function setTheme(theme, remember = true) {
  const value = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = value;
  if (remember) {
    try { localStorage.setItem(KEY, value); } catch (e) { /* storage blocked: only this visit */ }
  }
}

export function toggleTheme() {
  const next = getTheme() === "dark" ? "light" : "dark";
  setTheme(next);
  return next;
}

function savedTheme() {
  try { return localStorage.getItem(KEY); } catch (e) { return null; }
}

// Redraws the symbol, aria-pressed and aria-label of the toggle button.
export function refreshThemeToggle() {
  if (!currentButton) return;
  const dark = getTheme() === "dark";
  clear(currentButton);
  currentButton.appendChild(el("span", { text: dark ? "\u2600" : "\u263E", attrs: { "aria-hidden": "true" } }));
  currentButton.setAttribute("aria-pressed", String(dark));
  currentButton.setAttribute("aria-label", t(dark ? "theme_to_light" : "theme_to_dark"));
}

export function initThemeToggle(button) {
  currentButton = button;
  button.addEventListener("click", () => {
    toggleTheme();
    refreshThemeToggle();
  });
  window.addEventListener("language-changed", refreshThemeToggle);
  if (window.matchMedia) {
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    query.addEventListener("change", () => {
      // Only follow the system when the user has not chosen a theme.
      if (savedTheme() !== "light" && savedTheme() !== "dark") {
        setTheme(resolveTheme(null, query.matches), false);
      }
      refreshThemeToggle();
    });
  }
  refreshThemeToggle();
}
