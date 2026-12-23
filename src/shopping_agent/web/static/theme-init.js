// theme-init.js - a classic script (not a module) that runs before the page draws.
// It sets data-theme on <html> so a reload never flashes the wrong colours.
(function () {
  var saved = null;
  try { saved = localStorage.getItem("vivi-theme"); } catch (e) { /* storage blocked: follow the system */ }
  var dark = window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme =
    (saved === "light" || saved === "dark") ? saved : (dark ? "dark" : "light");
})();
