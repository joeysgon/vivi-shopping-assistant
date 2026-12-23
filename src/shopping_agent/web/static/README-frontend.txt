FRONT END GUIDE (for beginners)
================================
The screens are plain HTML, CSS and JavaScript. No build step, no npm, no CDN.
Everything the user or the server gives us is shown with textContent (never
HTML strings). Do not use innerHTML and friends anywhere.

FILES (all in this folder, served at the site root)
  index.html     the one page: header, language switch, research banner, <main id="view">, nav
  style.css      colours (CSS variables), cards, buttons, nav, banner, dialog, forms
  app.js         hash router, nav bar, language switch, research banner (exports navigate)
  dom.js         el(tag, props, ...children), clear, safeUrl, externalLink
  api.js         apiGet/apiPost/apiPut/apiDelete, ApiError {code, status, fields}
  i18n.js        t(key, values), getLang, setLang, loadTexts, initI18n, formatKr,
                 priorityWord, timelineWord
  components.js  shared widgets (see list below)
  views/         one file per screen: home add wishlist item purchases watch assistant

CONTRACT FOR VIEWS
  1. File /views/<name>.js exports:  export async function render(container, params)
     params = {id, query}  (id from #/item/<id>, query is a URLSearchParams, e.g. ?item=<id>)
     It may return a cleanup function (called before the next screen is drawn).
  2. Import helpers with absolute paths:  import { el } from "/dom.js";
     Never import from /app.js.
  3. Use t("key") for all words. Missing keys show the key itself.
  4. Forms: keep the typed values in a module-level object keyed by route, because the
     language switch calls render() again with the same params.
  5. After a research POST succeeds, send:
       window.dispatchEvent(new CustomEvent("research-started"));
     The frame then shows the progress banner and polls /api/research/status every 2 s.
  6. Listen to "language-changed" / "route-changed" on window if you need to.
  7. Links: use externalLink(url, text) for store links (http/https only, new tab, noopener).
     Inside the app use href="#/item/<id>" etc., or navigate() from /app.js is NOT for views:
     set location.hash instead.

ROUTES
  #/home (default)  #/wishlist  #/watch  #/purchases[?receipt=<purchase id>]  #/assistant[?item=<id>]  #/add  #/item/<id>
  A view file that does not exist yet shows "This screen is not ready yet."

SHARED WIDGETS (components.js)
  button(label, {onClick, variant, type, ariaLabel, disabled})   card(...children)
  sectionTitle(text)   emptyState(title, text, actionNode)   loadingBox(text)
  errorBox(error, onRetry)   verdictBadge({verdict, icon})   reasonText(verdictInfo)
  progressBar(ratio, label)   priceLabelText(priceLabel)   staleNote(days)
  fieldError(text)   formField({id, label, type, value, required, hint, error, options})
  confirmDialog(message, confirmLabel) -> Promise<boolean>
  Useful CSS classes: .card .option-card .chip .fab .btn .btn-primary .btn-secondary .btn-danger
  .muted .visually-hidden .verdict-<verdict>.

HOW TO TRY THE APP
  uv run python -m shopping_agent.web
  Open http://127.0.0.1:8000 in your browser. Use a temporary WISHLIST_PATH if you do
  not want to touch your real data.
