# Design Document

## Overview

This is a set of small changes on top of the existing dashboard. Nothing is redesigned. The work is in three layers:

1. **Look and feel (front end only):** the name Vivi, the subtitle, the logo, the favicon, the language buttons moving into the navigation, and the Light / Dark theme.
2. **Item page (front end):** an action row on every product card, instead of one row at the bottom of the page.
3. **A few additive back end changes**, needed because you asked to store the exact product that was bought and to hide options:
   - a `hidden_options` list on a saved report,
   - optional `product_link` and `option_index` fields on a purchase,
   - an optional `option_index` in the purchase request,
   - two small routes to hide and show options,
   - extra fields in two answers (the purchase of an item, and the hidden count).

Everything old keeps working: old data files load as before, old API calls give the same answers plus a few extra fields, and the research and verification code is not touched.

### Decisions (and why)

| Decision | Choice | Why, in simple words |
|---|---|---|
| Logo in the page | The SVG is written directly into `index.html` for the header, and built with DOM functions (`createElementNS`) for the empty state | `currentColor` only works for inline SVG. No `innerHTML` is used. |
| Logo file | `static/assets/vivi-logo.svg` is exactly the SVG you gave | The source of truth. A test compares the inline copy to it. |
| Favicon | A second file, `static/assets/vivi-favicon.svg`, with the same shapes. The outline colour comes from a CSS rule that follows the browser's light or dark mode. The purple check mark is unchanged. | A browser tab icon cannot use the page's text colour. Without this the outline would be black on a dark tab bar. |
| Theme storage | `localStorage` key `vivi-theme` with value `light` or `dark` | Simple. Missing or invalid means "follow the system". |
| Avoiding a flash of the wrong theme | A tiny classic script `static/theme-init.js` in `<head>` sets `data-theme` on `<html>` before the page draws | A module script runs too late. The file is external, so there is still no inline script. |
| Dark colours | CSS variables under `:root[data-theme="dark"]` | The same variable names are used everywhere, so nothing else changes. |
| Language buttons | Built inside `<nav>` by `app.js` below the tab list | They must sit under the Assistant tab on both layouts. |
| Option actions | One `actionRow()` function in `item.js`, used by every card and by the header when there is no report | One place to change, no duplicated handlers. |
| Hiding options | Index list on `SavedReport`, not a flag on `Option` | `Option` is also the shape the research AI fills in. Adding a field there would change what the AI is asked for. |
| Which product was bought | The browser sends only `option_index`. The server reads name, store and link from the saved report | The browser cannot make up a product name or link (Req 5.4). |
| Hidden options in numbers | One helper `visible_options(report)` is used by the verdict, Worth a look, purchase defaults and the chat context | So the numbers match what the user sees (Req 6.3). |

## Architecture

```mermaid
flowchart TD
    subgraph Browser
      Init[theme-init.js<br/>sets data-theme early] --> Page[index.html]
      Page --> App[app.js: header, nav + language buttons, theme toggle]
      App --> ItemJS[views/item.js: action row on every card]
      ItemJS --> Api[api.js]
    end
    Api --> Wish[routes_wishlist.py<br/>detail adds hidden_count, purchase<br/>NEW hide / show routes]
    Api --> Purch[routes_purchases.py<br/>purchase accepts option_index<br/>defaults accept option_index]
    Wish --> RS[(reports.json<br/>+ hidden_options)]
    Purch --> PS[(purchases.json<br/>+ product_link, option_index)]
    Wish --> Vis[verdict.visible_options]
    Purch --> Vis
    Vis --> Verdict[verdict / summary / chat context]
```

## Files that change

| File | Change |
|---|---|
| `static/assets/vivi-logo.svg` | NEW. Exactly your SVG. |
| `static/assets/vivi-favicon.svg` | NEW. Same shapes; outline follows the browser's light/dark mode. |
| `static/theme-init.js` | NEW. Classic script, about 10 lines, sets `data-theme`. |
| `static/theme.js` | NEW. Module: `resolveTheme(saved, systemDark)`, `getTheme()`, `setTheme(theme)`, `toggleTheme()`, `initThemeToggle(button)`. |
| `static/index.html` | Title, favicon links, `color-scheme` meta, theme init script, header with inline logo + name + subtitle + theme toggle; language group removed from the header. |
| `static/style.css` | Dark variables; header brand block; nav language row; action row; purchased badge; taller bottom bar. |
| `static/app.js` | Builds the language group inside the nav; header texts (name, subtitle, logo label, toggle label); theme toggle wiring. |
| `static/dom.js` | `svgEl()` helper (DOM-built SVG, no `innerHTML`). |
| `static/components.js` | `logo(size)` for the empty state; `actionRow(...)` styling helper if shared. |
| `static/views/home.js` | Logo in the empty state. |
| `static/views/item.js` | Action row on every card and in the header when there is no report; purchase form per option; hide / show hidden; purchased badge; old bottom buttons removed. |
| `static/views/wishlist.js` | Purchased row shows the bought product. |
| `static/views/purchases.js` | Shows the bought product name and an "Open in store" button when there is a link. |
| `static/views/assistant.js` | Reads `?about=` and fills the input field (does not send it). |
| `src/shopping_agent/ui_texts.py` | New keys in both languages (name, subtitle, theme, actions, hidden, purchased line). |
| `src/shopping_agent/texts.py` | Terminal welcome text and report title say Vivi. New error text for an unknown option. |
| `src/shopping_agent/report_store.py` | `SavedReport.hidden_options: list[int] = []`. |
| `src/shopping_agent/purchase_store.py` | `PurchaseRecord.product_link`, `option_index` (both optional); `add()` takes them as optional arguments. |
| `src/shopping_agent/verdict.py` | `visible_options(report)`; `compute_verdict` and `confirmed_prices` use it. |
| `src/shopping_agent/summary.py` | `worth_a_look` uses `visible_options`. |
| `src/shopping_agent/web/chat.py` | `build_context` leaves out hidden options. |
| `src/shopping_agent/web/routes_wishlist.py` | Detail answer: hidden options left out, `hidden_count`, `recommendation_hidden`, `purchase`, `is_purchased` per option; list answer: `purchase` per item; routes to hide and show options. |
| `src/shopping_agent/web/routes_purchases.py` | `option_index` on purchase and on purchase-defaults. |
| `README.md`, tests | Name, theme, actions, checklist; tests that checked the old name or texts are updated. |

Not touched: `research.py`, `verify.py`, `tools.py`, `report.py` logic (only the title text), `jobs.py`, the verdict thresholds.

## Components and Interfaces

### Theme

`theme-init.js` (classic script, in `<head>` before the stylesheet):

```js
// Runs before the page draws, so a reload never flashes the wrong theme.
(function () {
  var saved = null;
  try { saved = localStorage.getItem("vivi-theme"); } catch (e) {}
  var dark = window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = (saved === "light" || saved === "dark") ? saved : (dark ? "dark" : "light");
})();
```

`theme.js` (module used by `app.js`):

```js
export function resolveTheme(saved, systemDark)   // saved "light"/"dark" wins; anything else follows the system
export function getTheme()                        // reads data-theme from <html>
export function setTheme(theme, remember = true)  // sets data-theme; saves in localStorage inside try/catch
export function toggleTheme()                     // light <-> dark, returns the new theme
export function initThemeToggle(button)           // sets icon, aria-pressed, aria-label; handles click;
                                                  // follows the system when nothing is saved
```

The toggle button shows a sun or moon symbol (unicode, plus an `aria-label` such as "Switch to dark mode"). `aria-pressed` is `true` in dark mode.

CSS:

```css
:root { color-scheme: light; /* existing light variables unchanged */ }
:root[data-theme="dark"] { color-scheme: dark; /* dark variables below */ }
```

Dark palette (every text and background pair is checked to be at least 4.5 to 1 by a test):

| Variable | Light (unchanged) | Dark |
|---|---|---|
| `--bg` | `#F7F6F3` | `#0F1115` |
| `--card` | `#FFFFFF` | `#181B21` |
| `--text` | `#111827` | `#F3F4F6` |
| `--muted` | `#4B5563` | `#A7B0BE` |
| `--accent` | `#0F766E` | `#2DD4BF` |
| `--accent-contrast` | `#FFFFFF` | `#042F2E` |
| `--border` | `#E5E7EB` | `#2F3542` |
| `--green-text` / `--green-bg` | `#166534` / `#DCFCE7` | `#86EFAC` / `#14532D` |
| `--amber-text` / `--amber-bg` | `#92400E` / `#FEF3C7` | `#FCD34D` / `#78350F` |
| `--blue-text` / `--blue-bg` | `#1E40AF` / `#DBEAFE` | `#BFDBFE` / `#1E3A8A` |
| `--grey-text` / `--grey-bg` | `#374151` / `#F3F4F6` | `#E5E7EB` / `#1F2937` |
| `--error-text` / `--error-bg` | `#B91C1C` / `#FEE2E2` | `#FCA5A5` / `#7F1D1D` |

The values may be nudged during the build if a pair misses 4.5 to 1. The tests decide, not the table. The `.banner`, `.dialog::backdrop`, `.btn-danger`, `.input` borders and `.stale-note` use these variables, so they follow the theme. The purple check mark `#7C5CFF` (on `#0F1115` about 4.6 to 1, on white about 4.9 to 1) is a graphic and stays unchanged.

### Header and logo

```html
<header class="app-header">
  <a class="brand" href="#/home" id="brand">
    <svg class="brand-logo" id="brand-logo" viewBox="0 0 64 64" role="img" aria-label="Vivi logo"> …exact paths… </svg>
    <span class="brand-text">
      <span class="app-name" id="app-name">Vivi</span>
      <span class="app-subtitle" id="app-subtitle">Your shopping assistant</span>
    </span>
  </a>
  <button type="button" id="theme-toggle" class="theme-toggle" aria-pressed="false"></button>
</header>
```

CSS: `.brand-logo { height: 38px; width: 38px; color: var(--text); }`, `.app-subtitle { font-size: 0.8rem; font-weight: 400; color: var(--muted); display: block; }`.

The favicon is declared with `<link rel="icon" type="image/svg+xml" href="/assets/vivi-favicon.svg">`.

### Navigation with the language buttons

`drawNav()` builds the tab list as today, then adds below it:

```js
<div class="lang-switch" id="lang-switch" role="group" aria-label="Language">
  <button id="lang-en" data-lang="en" aria-pressed="true">EN</button>
  <button id="lang-no" data-lang="no" aria-pressed="false">NO</button>
</div>
```

The ids, labels, `aria-pressed` handling and the click handler (`switchLanguage`) are the existing ones. Because `drawNav()` clears and rebuilds the nav on each screen change, the group is created inside it and the listeners are attached when it is created.

Layout:

- Wide screen (side bar): the group sits right under the Assistant tab, in the same column.
- Narrow screen (bottom bar): the bar becomes two rows, tabs on top and the language buttons below. `--nav-height` grows from 64px to 120px on narrow screens, and the page padding and the floating add button follow the variable.

### Item page: the action row

```js
// item.js
function actionRow(target) {
  // target = { kind: "reference" | "option" | "item", option?: {...} }
  return el("div", { class: "action-row", attrs: { role: "group", "aria-label": ... } },
    item.status !== "purchased" ? button(t("btn_mark_purchased"), { onClick: () => openPurchase(target) }) : null,
    link(t("item_ask_assistant"), "#/assistant?item=" + id + about(target)),
    button(t("btn_edit"), { onClick: openEdit }),            // the same edit form for every card
    button(t("btn_remove"), { variant: "danger", onClick: () => remove(target) }));
}
```

- `target.kind === "reference"` is the card of the original option. Mark as purchased passes its `option_index`, so the prefilled store and price are the ones on that card. Edit and Remove are the existing ones (edit the item, remove the whole item with confirmation).
- `target.kind === "option"` is an alternative. Edit opens the same item edit form. Remove asks for confirmation and calls the hide route.
- `target.kind === "item"` is used in the page header only when there is no saved report. It is the same row with the existing handlers and no option.
- `about(target)` adds `&about=<name> (<store>)` for an option, and nothing for the reference product or the item.
- CSS: `.action-row { position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; gap: 8px; background: var(--card); padding: 8px 0; }` inside the card, so it stays at the top while that card scrolls. It wraps on narrow screens, and all buttons stay at least 44px high.
- The old `item-actions` block at the bottom of `item.js` is deleted in the same change, so there are no duplicates.

Purchase form: `openPurchase(target)` stores `option_index` in the form state (when the target has one). The form shows a line "Recording: <option name>". Defaults are loaded from `purchase-defaults?option_index=N`. On save the browser sends `{store_name, price, purchased_on, option_index}`. Form state is kept per item, as today, so a language switch does not lose it.

Purchased display: when `item.status === "purchased"`, the page shows a line with the bought product (`purchase.product_name`, store, price) and an "Open in store" button when `purchase.product_link` is set. The matching card gets a "Purchased" chip (icon and word). Old purchase records have no `option_index`: then the reference card gets the chip.

Hidden options: the detail answer leaves hidden options out. When `hidden_count > 0` the page shows a note "N option(s) hidden" with a "Show hidden options" button. If `recommendation_hidden` is true, the recommendation block is replaced by a short note and the "show hidden" button.

Assistant: `assistant.js` reads `query.get("about")`. When present and the input field is empty, it fills the field with that text (never sends it) and moves focus to it.

### Back end additions

`report_store.py`:

```python
class SavedReport(BaseModel):
    ...                                  # existing fields
    hidden_options: list[int] = []       # indexes into result.options that the user hid
```

`verdict.py`:

```python
def visible_options(report) -> list[tuple[int, Option]]:
    """Options of a saved report that are not hidden, as (index, option) pairs."""
    hidden = set(report.hidden_options)
    return [(i, o) for i, o in enumerate(report.result.options) if i not in hidden]
```

`confirmed_prices` and `compute_verdict` take their options from `visible_options(report)`. The thresholds are not touched. `summary.worth_a_look`, the purchase defaults and `chat.build_context` use `visible_options` too.

`purchase_store.py`:

```python
class PurchaseRecord(BaseModel):
    ...                                  # existing fields
    product_link: str | None = None      # store link of the bought product (http or https only)
    option_index: int | None = None      # which option of the saved report was bought
```

`PurchaseStore.add(item_id, product_name, store_name, price, purchased_on, product_link=None, option_index=None)`. Old files load because both fields default to `None`.

`routes_purchases.py`:

- `PurchaseBody` gets `option_index: int | None = None`.
- `POST /api/wishlist/{id}/purchase`: when `option_index` is given, the server loads the saved report. It rejects (`422`, code `invalid_option`, text from `texts.ERR_OPTION_NOT_FOUND`, no file changed) when there is no report, the index is out of range, or the option is hidden. Otherwise `product_name` is the option's name, `product_link` is its store link when that starts with `http://` or `https://`, and `option_index` is saved. Without `option_index` everything works as today.
- `GET /api/wishlist/{id}/purchase-defaults?option_index=N`: the store and price come from that option when its price is confirmed. Without the parameter the answer is as today, but hidden options are skipped.

`routes_wishlist.py`:

- Detail: `report.options` leaves out hidden options but keeps each option's original `index`. New fields: `report.hidden_count`, `report.recommendation_hidden`, `purchase` (the latest purchase of the item, with `price_display`, or `null`) and `is_purchased` on each option block.
- List: each item gets `purchase` (or `null`).
- `POST /api/wishlist/{id}/options/{index}/hide`: `404` for an unknown item, `400` code `invalid_option` for a missing report, an index out of range, or the original option; otherwise adds the index to `hidden_options` (no duplicates) and returns `{"hidden_options": [...]}`.
- `POST /api/wishlist/{id}/options/show-all`: sets `hidden_options` to `[]`.
- A new research job replaces the saved report, so the hidden list starts empty again (Req 6.7). No change is needed in `jobs.py`.

### Texts

New keys, in both languages with the same placeholders: `app_subtitle`, `logo_label`, `theme_to_dark`, `theme_to_light`, `item_recording_option` (`{name}`), `item_bought_line` (`{name}`, `{store}`, `{price}`), `item_purchased_badge`, `item_hidden_note` (`{count}`), `btn_show_hidden`, `confirm_hide_option` (`{name}`), `item_recommendation_hidden`, `btn_open_purchase_store`. Changed values: `app_title` ("Vivi" in both), `welcome_title` ("Welcome to Vivi!" / "Velkommen til Vivi!"), `texts.WELCOME` and `REPORT_TITLE` in the terminal texts ("Vivi research report" / "Vivi undersøkelsesrapport").

## Data Models

`reports.json`: each saved report may now also contain `"hidden_options": [2]`. A file without the field is read as `[]`.

`purchases.json`: each record may now also contain `"product_link": "https://…"` and `"option_index": 1`. A file without them is read as `None`.

Neither file is rewritten on start-up. A file only changes when the user hides or shows an option, or records a purchase.

## Error Handling

| Problem | What the user sees | Requirement |
|---|---|---|
| Purchase for an option that does not exist, is hidden, or when there is no saved report | Clear message in the current language; no file changes | 5.7 |
| Hide an option that does not exist, or the reference product | Clear message; no file changes | 6.8, 6.10 |
| `localStorage` blocked | The theme still switches for this visit; nothing is saved; no error | 3.7 |
| Invalid purchase fields | The same field messages as today | 5.8 |
| Logo or favicon file missing | The inline header logo still shows; the browser shows its default tab icon | 1.5 |

## Testing Strategy

- **Property tests** (`hypothesis`, at least 100 examples) for the three new rules about data: hidden options in the numbers, hide and show, and which product is recorded.
- **Example tests** with `TestClient` for the new routes and fields, and that old calls and old files still work.
- **File checks** for the logo (exact shapes and colours, same as the inline copy), the favicon, the contrast of every pair in both themes, the order of the nav content, no forbidden DOM functions, and no inline scripts.
- **Node checks** (node comes from the `nodejs-wheel-binaries` dev dependency): `resolveTheme` examples, and the render check from the dashboard spec extended to draw every screen in both languages and both themes, including an item with a saved report, a purchased option and a hidden option.
- **Manual checklist** in the README for what needs a real browser: the look in both themes on a phone-width window, the favicon in the tab, and marking an alternative as purchased.

Each property test has the comment `# Feature: vivi-ui-update, Property N: …`.

## Correctness Properties

### Property 1: Hidden options are ignored by the numbers

*For any* saved report and any set of hidden option indexes, the verdict, the best price, the Worth a look entry and the purchase defaults are exactly the ones computed from the report with the hidden options removed. When all options with a confirmed price are hidden, the verdict is `wait` with the "no price could be confirmed" reason.

**Validates: Requirements 6.3**

### Property 2: Hiding and showing do not change the data

*For any* saved report, hiding any set of non-original options and then showing them all leaves `result` equal to the original `result` and `hidden_options` empty. The original option can never be hidden, an index outside the options is rejected, and a rejected call changes nothing in the file.

**Validates: Requirements 6.1, 6.6, 6.8, 6.10**

### Property 3: The recorded product is the chosen option

*For any* saved report and any visible option index, recording a purchase with that `option_index` saves a record whose product name, store link and option number come from that option in the report (the link only when it starts with `http://` or `https://`, otherwise none), whose store name and price are the validated values sent, and sets the item to purchased. A hidden, missing or out-of-range index is rejected and changes no file.

**Validates: Requirements 5.3, 5.4, 5.5, 5.7**

### Property 4: Old data still reads

*For any* saved report without `hidden_options` and any purchase record without `product_link` or `option_index`, the stores load them with the defaults (empty list and `None`), and the detail, list and purchases answers contain them without errors.

**Validates: Requirements 5.11, 6.9, 7.5, 8.3**

### Property 5: Theme resolution

*For any* saved value (`"light"`, `"dark"`, `null` or any other text) and any system setting, `resolveTheme` returns the saved value when it is `"light"` or `"dark"`, and otherwise the system setting.

**Validates: Requirements 3.4, 3.5**

### Property 6: Every colour pair is readable in both themes

*For every* text and background pair in the light and dark variable sets that the design lists (text, muted and accent text on background and card; accent contrast on accent; each status pair; the error pair; the pairs used by verdict badges, banners and dialogs), the contrast ratio is at least 4.5 to 1.

**Validates: Requirements 3.8, 3.9**

### Property 7: Texts exist in both languages

*For every* key in the English UI texts, the Norwegian UI texts have the same key with the same placeholders, and the other way round. This is the existing property from the dashboard spec and it now also covers the new keys.

**Validates: Requirements 8.6**

## Requirement Coverage Notes

- **Example tests:** 1.1 to 1.4, 1.6, 1.7, 1.10, 2.1 to 2.7, 3.1 to 3.7, 3.10, 3.12, 4.1 to 4.14, 5.1, 5.2, 5.6, 5.8 to 5.11, 6.2, 6.4, 6.5, 6.7, 7.1 to 7.6, 8.1 to 8.7, 9.1 to 9.4.
- **File checks:** 1.5, 1.8, 1.9, 1.11, 1.12.
- **Manual run in a real browser:** the look in both themes, the favicon in the tab, wrapping of the action row on a phone, 3.11, 9.5.
