# Implementation Plan: Vivi UI Update

## Overview

Small, separate steps. First the small back end additions that the item page needs. Then the name and logo, the language buttons, the theme, and last the action row on every product card. Every task finishes with a short note about what it changed in each file. The research and verification code, the verdict thresholds and the existing data files are not changed. The language is Python for the back end and plain JavaScript for the front end.

## Notes

- Tasks marked with `*` are optional tests.
- Tests never call Bedrock or the internet. They use fakes and temporary data folders, never `data/`.
- Property tests use `hypothesis` with at least 100 examples and the comment `# Feature: vivi-ui-update, Property N`.
- New front end text keys go into `ui_texts.py` in both languages, inside a delimited block with a task-specific prefix, so parallel tasks do not clash.
- A real browser is not available here. The front end is checked with file checks, Node syntax checks, and the Node render check. The README has a short checklist for your own browser.
- Existing tests that check the old name or old texts are updated to "Vivi".

## Tasks

- [x] 1. Back end additions
  - [x] 1.1 Add hidden options to the saved report and use them in the numbers
    - `report_store.py`: `SavedReport.hidden_options: list[int] = []`; old files load with an empty list and are not rewritten
    - `verdict.py`: `visible_options(report)`; `confirmed_prices` and `compute_verdict` use it; thresholds unchanged
    - `summary.py` (`worth_a_look`) and `web/chat.py` (`build_context`) use `visible_options`
    - _Requirements: 6.1, 6.3, 6.9, 8.1_
  - [x] 1.2 Write property test for hidden options in the numbers
    - **Property 1: Hidden options are ignored by the numbers**
    - **Validates: Requirements 6.3**
  - [x] 1.3 Record the bought option in a purchase
    - `purchase_store.py`: `PurchaseRecord.product_link` and `option_index` (optional); `add()` takes them as optional arguments; old files load
    - `routes_purchases.py`: optional `option_index` in the purchase request and in `purchase-defaults`; the server reads name, store link and index from the saved report; rejects a missing, out-of-range or hidden option with `ERR_OPTION_NOT_FOUND` (new text in both languages) without changing any file; without `option_index` everything works as today; purchase defaults skip hidden options
    - _Requirements: 5.1, 5.3, 5.4, 5.5, 5.6, 5.7, 5.11, 8.2_
  - [x] 1.4 Write property test for the recorded product
    - **Property 3: The recorded product is the chosen option**
    - **Validates: Requirements 5.3, 5.4, 5.5, 5.7**
  - [x] 1.5 Add hide and show routes and the extra answer fields
    - `routes_wishlist.py`: `POST /api/wishlist/{id}/options/{index}/hide` and `POST /api/wishlist/{id}/options/show-all`; the original option and bad indexes are rejected with a clear message and no file change
    - Detail answer: hidden options left out (each option keeps its original `index`), `report.hidden_count`, `report.recommendation_hidden`, `purchase` (latest purchase with `price_display` or null), `is_purchased` on each option block (an old record without `option_index` marks the original); list answer: `purchase` per item
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 6.7, 6.8, 6.10, 7.1, 7.2, 8.2_
  - [x] 1.6 Write property test for hide and show
    - **Property 2: Hiding and showing do not change the data**
    - **Validates: Requirements 6.1, 6.6, 6.8, 6.10**
  - [x] 1.7 Write property test and example tests for old data
    - **Property 4: Old data still reads**
    - Example tests: old calls and answers still work, a new research replaces the report and clears hidden options, viewing pages does not rewrite the data files
    - **Validates: Requirements 5.11, 6.7, 6.9, 7.5, 8.2, 8.3**

- [x] 2. The name Vivi, the subtitle and the logo
  - [x] 2.1 Build the brand header, logo files and favicon
    - New `static/assets/vivi-logo.svg` (exactly the SVG from the request) and `static/assets/vivi-favicon.svg` (same shapes, outline colour from a `prefers-color-scheme` rule, check mark `#7C5CFF`)
    - `index.html`: title and favicon link, header with the inline logo (`currentColor` outline), name "Vivi" and the subtitle, accessible name for the logo; `dom.js`: `svgEl()` helper built with DOM functions; `components.js`: `logo(size)`
    - `style.css`: brand block (logo 38px high, subtitle smaller and lighter); `app.js`: header texts from `ui_texts` (`app_title` "Vivi", `app_subtitle`, `logo_label`) in both languages
    - Light colours, fonts and layout otherwise unchanged
    - _Requirements: 1.1, 1.4, 1.5, 1.6, 1.8, 1.9, 1.10, 1.11, 1.12_
  - [x] 2.2 Rename in the terminal texts and update old tests
    - `texts.py`: `WELCOME` and `REPORT_TITLE` say Vivi in both languages; `ui_texts.py`: `welcome_title` says Vivi in both languages
    - Update tests that check the old name or texts; add a test for the new texts in both languages
    - _Requirements: 1.2, 1.3, 8.4, 8.7_
  - [x] 2.3 Show the logo in the Home empty state
    - `views/home.js`: the logo at about 64px above the welcome text, using `components.logo`
    - _Requirements: 1.7_
  - [x] 2.4 Write file checks for the logo
    - The logo file has the exact paths and colours of the request; the inline header logo and the favicon have the same shapes; the favicon has a light and dark outline rule and a purple check mark; the header logo is between 36 and 40 pixels; the `logo` component sets a translated accessible name
    - _Requirements: 1.5, 1.6, 1.8, 1.10, 1.11, 1.12_

- [x] 3. Move the language buttons
  - [x] 3.1 Put the language buttons inside the navigation, below the Assistant tab
    - `app.js`: `drawNav()` builds the language group below the tab list, with the same ids, labels, `aria-pressed` handling and click handler; `index.html`: group removed from the header
    - `style.css`: group placement for the side bar (right under the Assistant tab) and for the bottom bar (second row, `--nav-height` taller), page padding and floating add button follow the variable
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

- [x] 4. Light and dark theme
  - [x] 4.1 Add the theme toggle and the dark colours
    - New `static/theme-init.js` (classic script in `<head>`, before the stylesheet) and `static/theme.js` (`resolveTheme`, `getTheme`, `setTheme`, `toggleTheme`, `initThemeToggle`); `localStorage` access inside try/catch
    - `index.html`: `color-scheme` meta, init script, toggle button in the header; `app.js`: wire the toggle, translated label and `aria-pressed`; `ui_texts.py`: `theme_to_dark`, `theme_to_light`
    - `style.css`: `:root[data-theme="dark"]` variables (the light variables stay exactly as they are); replace any hard-coded colour that would not follow the theme; the logo outline follows `--text`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 3.11, 3.12_
  - [x] 4.2 Write example and property tests for theme resolution
    - **Property 5: Theme resolution**, run with Node (skipped when Node is missing), plus an example with a storage that throws
    - **Validates: Requirements 3.4, 3.5, 3.7**
  - [x] 4.3 Write the contrast test for both themes
    - **Property 6: Every colour pair is readable in both themes**, over the listed pairs in the light and the dark variable sets; an example check that the light variables are unchanged
    - **Validates: Requirements 3.8, 3.9, 3.11**

- [x] 5. Actions on every product card
  - [x] 5.1 Put the action row on every card and fix purchasing of options
    - `views/item.js`: `actionRow(target)` at the top of every card and in the header when there is no saved report; order Mark as purchased, Ask the assistant about this, Edit, Remove; sticky at the top of its card and wrapping on narrow screens; no row for Mark as purchased when the item is purchased
    - Mark as purchased per option with the "Recording: <name>" line and `option_index` (the reference card passes its own option index); Edit opens the item edit form; Remove on an alternative asks for confirmation and hides it; Remove on the reference product keeps removing the whole item
    - Hidden note with count and "Show hidden options"; recommendation note when the recommended option is hidden; bought product line and "Purchased" chip on the matching card; "Open in store" and "Hide details" kept; the old bottom action buttons removed
    - New file `static/views/item-actions.css` for the new styles, loaded from `item.js`; new `item_` text keys in both languages
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.10, 4.11, 4.12, 4.13, 4.14, 5.1, 5.2, 5.3, 5.8, 6.2, 6.4, 6.5, 6.6, 7.2_
  - [x] 5.2 Show the bought product in the other screens
    - `views/wishlist.js`: purchased badge and a line with the bought product, store and price
    - `views/purchases.js`: product name on each record and an "Open in store" button for safe links; records without a link look as before
    - `views/assistant.js`: reads `?about=` and fills the input field (never sends it)
    - _Requirements: 4.7, 7.1, 7.3, 7.4, 7.5, 7.6_
  - [x] 5.3 Write file checks and example tests for the item page
    - Both views and the item view contain no forbidden DOM functions; the old bottom action block is gone; the action row has the four actions in order; every `t("...")` key exists in both languages; `item.js` sends `option_index` only from a click handler
    - _Requirements: 4.2, 4.5, 4.12, 8.5, 8.6_

- [x] 6. Checkpoint: everything so far
  - Run `uv run pytest` and make sure everything passes, old and new. Ask the user if questions come up.

- [x] 7. Final checks, README and the local link
  - Extend the Node render check: every screen in both languages and both themes, an item with a saved report, one with a purchased researched option, one with a hidden option, and an item with no report
  - README: the new name, the theme toggle, the action row, hiding options, and a short manual checklist for both themes, both languages, the header logo, the favicon, the empty Home screen and marking an alternative as purchased
  - Run `uv run pytest`, start the dashboard, call the main routes with `curl`, check that your data files are unchanged by viewing pages, stop the server, and clean up scratch files
  - Report: the local link `http://127.0.0.1:8000`, what was tested in both themes and both languages, what was confirmed about the logo and about marking an alternative as purchased, and every file that was changed
  - _Requirements: 8.3, 8.4, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_

## Task Dependency Graph

```json
{
"waves": [
  { "id": 0, "tasks": ["1.1", "1.3", "2.1"] },
  { "id": 1, "tasks": ["1.2", "1.4", "1.5", "2.2", "2.3", "3.1"] },
  { "id": 2, "tasks": ["1.6", "1.7", "2.4", "4.1", "5.1"] },
  { "id": 3, "tasks": ["4.2", "4.3", "5.2", "5.3"] },
  { "id": 4, "tasks": ["6"] },
  { "id": 5, "tasks": ["7"] }
]
}
```
