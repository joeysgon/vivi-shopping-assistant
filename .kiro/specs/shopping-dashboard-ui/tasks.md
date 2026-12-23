# Implementation Plan: Shopping Dashboard UI

## Overview

We build the dashboard from the bottom up. First the storage and the pure logic (verdicts, totals), which are easy to test. Then the texts, the back end routes, and last the screens. Tasks marked with `*` are optional tests. The terminal app must keep working and its 103 existing tests must keep passing after every task. The language is Python for the back end and plain JavaScript for the front end.

## Notes

- Tests never call Bedrock or the internet. They use fakes.
- Each property test uses `hypothesis` with at least 100 examples and a comment `# Feature: shopping-dashboard-ui, Property N`.
- The screens cannot be tested by an automatic browser here. Task 8 checks them with file checks and API calls, and Task 9 gives you a short checklist to try in your own browser.
- Every new file starts with a short comment that says what it is for, in plain English.

## Tasks

- [x] 1. Set up the web package
  - Add `fastapi` and `uvicorn` with `uv add`
  - Create the `src/shopping_agent/web/` package with an empty `static/` folder and a `views/` folder inside it
  - Write `jsonio.py` with `read_json(path, default)` and `write_json(path, data)` (temp file, then `os.replace`, creates the folder, bad JSON raises `JsonFileError`)
  - Add the script `shopping-agent-web = "shopping_agent.web.__main__:main"` to `pyproject.toml`, and add `data/reports.json` and `data/purchases.json` to `.gitignore`
  - _Requirements: 1.1, 15.2, 15.4_

- [x] 2. Build the storage
  - [x] 2.1 Extend the wishlist storage
    - `models.py`: `WishlistItem.status` may be `"active"` or `"purchased"`
    - `wishlist_store.py`: add `get_by_id`, `update` (only name, link, budget, requirements, priority, timeline), `remove` and `set_status`
    - Keep the number-based `get` and every existing test working
    - _Requirements: 4.4, 4.5, 9.4, 15.8_
  - [x] 2.2 Write `report_store.py` with `SavedReport` and `ReportStore`
    - Methods: `get`, `save` (replaces the old report for that item), `all`, `remove`; file `data/reports.json` with `"version": 1`
    - _Requirements: 5.5, 5.10, 15.3_
  - [x] 2.3 Write property test for saved reports
    - **Property 4: Saved reports round trip**
    - **Validates: Requirements 5.5, 5.10, 15.3**
  - [x] 2.4 Write `purchase_store.py` with `PurchaseRecord`, `validate_purchase` and `PurchaseStore`
    - `validate_purchase` raises `ValueError` naming the field: store name not empty, price greater than 0, date is real and not in the future
    - Methods: `add`, `update`, `remove`, `all`; file `data/purchases.json`
    - _Requirements: 9.3, 9.4, 9.7, 15.3_
  - [x] 2.5 Write property test for purchases
    - **Property 5: Purchases round trip and effects** (store round trip and record fields here; the item status effect is tested again in the API tests)
    - **Validates: Requirements 9.4, 15.3**
  - [x] 2.6 Write property test for purchase validation
    - **Property 6: Purchase input is validated**
    - **Validates: Requirements 9.3**

- [x] 3. Build the pure logic
  - [x] 3.1 Write `verdict.py`
    - `confirmed_prices`, `compute_verdict` (thresholds 0.85, 1.00, 1.10 of the budget), `report_age_days`, `is_stale` (more than 3 days), using `report.effective_price`
    - Reasons are keys with number values, and never speak about the future
    - _Requirements: 6.3, 6.11, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 13.3_
  - [x] 3.2 Write property test for verdicts
    - **Property 1: Verdict follows the rules**
    - **Validates: Requirements 6.3, 6.11, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**
  - [x] 3.3 Write property test for staleness
    - **Property 10: Reports go stale after 3 days**
    - **Validates: Requirements 13.3**
  - [x] 3.4 Write `summary.py`
    - `sort_items` (priority or creation time), `planning_items`, `worth_a_look`, `purchased_summary`, `home_summary` and `purchases_view` (search, store filter, newest first, yearly totals)
    - _Requirements: 2.2, 2.3, 2.5, 4.2, 8.1, 8.2, 8.3, 8.4, 9.5, 9.6_
  - [x] 3.5 Write property test for worth a look
    - **Property 2: Worth a look selection and order**
    - **Validates: Requirements 2.3, 8.1, 8.2, 8.3, 8.4**
  - [x] 3.6 Write property test for the home summary
    - **Property 3: Home summary limits and totals**
    - **Validates: Requirements 2.2, 2.5, 9.5**
  - [x] 3.7 Write property test for the purchases view
    - **Property 7: Purchases view filters, order and totals**
    - **Validates: Requirements 9.5, 9.6**
  - [x] 3.8 Write property test for sorting
    - **Property 11: Sorting the wishlist**
    - **Validates: Requirements 4.2**

- [x] 4. Checkpoint: storage and logic
  - Run `uv run pytest` and make sure everything passes, including the 103 older tests. Ask the user if questions come up.

- [x] 5. Build the UI texts
  - [x] 5.1 Write `ui_texts.py` with `EN_UI` and `NO_UI`
    - Tab names, section titles, verdict words and reasons, empty states, form labels and field errors, loading and error texts, price labels, banners, progress lines, the Watch message, chat suggestions, and the "coming later" notes
    - `get_ui_texts(lang)` returns the UI texts together with the words from `texts.py` that the screens need (priority and timeline words, the "prices may have changed" note)
    - _Requirements: 12.1, 12.6, 13.4, 14.7_
  - [x] 5.2 Write property test for the UI texts
    - **Property 12: UI texts exist in both languages**
    - **Validates: Requirements 12.1**

- [x] 6. Build the back end
  - [x] 6.1 Write the app skeleton, security and language routes
    - `web/app.py` app factory (builds the stores from the settings, includes the routers), `web/security.py` (Host and Origin check, `403` otherwise), `web/__main__.py` (start with uvicorn on `127.0.0.1:8000`, print the address, print missing settings clearly), static files mounted at `/`
    - `web/routes_misc.py`: `GET /api/texts`, `GET` and `PUT /api/language` (saved in `preferences.json`), a shared error shape with `fields`
    - Do not send settings or keys to the browser
    - _Requirements: 1.1, 1.2, 1.3, 1.5, 1.6, 12.2, 12.4, 15.5, 15.6_
  - [x] 6.2 Write the wishlist routes in `web/routes_wishlist.py`
    - `GET /api/wishlist`, `POST`, `GET /{id}` (saved report, verdict, option blocks with `price_display`, `price_label`, `budget_fit`, stale flag, language note, cut-short flag), `PUT`, `DELETE` (also removes the saved report)
    - Same validation as the terminal, errors name the fields, nothing is saved when invalid
    - A broken wishlist file returns a clear error and stays unchanged
    - _Requirements: 3.2, 3.3, 3.4, 4.1, 4.2, 4.4, 4.5, 4.6, 5.9, 6.4, 6.6, 6.8, 6.9, 6.10, 12.6, 12.7, 13.1, 13.2, 13.3, 15.6_
  - [x] 6.3 Write property test for API validation
    - **Property 8: The API validates like the terminal**
    - **Validates: Requirements 3.2, 4.4, 15.6**
  - [x] 6.4 Write property test for option blocks
    - **Property 9: Option blocks show only confirmed prices with labels**
    - **Validates: Requirements 6.4, 6.8, 6.9, 13.1, 13.2**
  - [x] 6.5 Write `web/jobs.py` and `web/routes_research.py`
    - One background research job at a time; progress lines from `ResearchBudget.on_progress`; same limits as the terminal; on success save a `SavedReport` with the current language and the cut-short flag; on failure keep the old report and keep the error message
    - `POST /api/wishlist/{id}/research` (`409` when busy), `GET /api/research/status`
    - _Requirements: 5.2, 5.3, 5.4, 5.5, 5.7, 5.8, 5.9, 5.10, 12.5_
  - [x] 6.6 Write `web/routes_purchases.py`
    - `GET /api/home`, `GET /api/watch`, `GET /api/wishlist/{id}/purchase-defaults`, `POST /api/wishlist/{id}/purchase`, `GET /api/purchases`, `PUT` and `DELETE /api/purchases/{id}` (delete sets the item back to active)
    - No route can buy anything
    - _Requirements: 2.1, 2.8, 8.4, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 11.4_
  - [x] 6.7 Write `web/chat.py` and the chat route
    - Chat agent with no tools, `build_context` from saved data, structured `ChatAnswer` with an optional `suggest_research_item_id`, answers in the current language, the same Bedrock help text on access errors, never starts a research job by itself
    - `POST /api/chat` takes the question, the last messages and an optional item id
    - _Requirements: 10.1, 10.3, 10.4, 10.6, 10.7, 10.9, 10.10, 12.5_
  - [x] 6.8 Write API example tests with `TestClient`
    - Temporary data folder, fake engine, fake chat model: start-up values, local-only host check and `403` for a foreign `Origin`, no secrets in any answer, add and read back from the wishlist file, remove item, progress lines and one job at a time, failed research keeps the old report, cut-short flag, purchase flow and item status, delete purchase restores active, Watch list, chat uses saved data and never starts research, chat model error message, language saved in the preferences file, price shown as "7 670 kr", language note on an old report, the terminal tests still pass
    - _Requirements: 1.2, 1.3, 1.6, 2.8, 3.4, 4.5, 5.2, 5.3, 5.4, 5.7, 5.8, 5.9, 6.6, 9.2, 9.7, 9.8, 10.1, 10.3, 10.4, 10.6, 10.7, 10.9, 10.10, 11.4, 12.4, 12.5, 12.6, 12.7, 15.8_

- [x] 7. Checkpoint: back end
  - Run `uv run pytest`, then start the server with `uv run python -m shopping_agent.web`, call `GET /api/home` and `GET /api/texts?lang=no` with `curl`, and stop the server. Ask the user if questions come up.

- [x] 8. Build the screens
  - [x] 8.1 Build the page frame
    - `static/index.html`, `style.css` (palette, 44 px targets, focus outline, narrow and wide layouts, nav bar at the bottom or at the side), `dom.js` (safe `el` helper, no `innerHTML` with data), `api.js` (fetch with loading and error handling and a "Try again" box), `i18n.js` (`t(key, values)`), `app.js` (hash router, nav bar with five tabs, language switch on every screen, research banner that asks the status every 2 seconds)
    - _Requirements: 11.1, 11.2, 11.3, 11.5, 12.2, 12.3, 13.5, 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.8, 14.9, 15.5_
  - [x] 8.2 Build the Home and Add item screens
    - `views/home.js`: Worth a look now, Planning, Purchased, calm empty line, welcome state, floating add button
    - `views/add.js`: three steps, field messages, keeps values, offers research after saving
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 3.1, 3.3, 3.5, 14.7_
  - [x] 8.3 Build the Wishlist and Item screens
    - `views/wishlist.js`: list with verdicts, sorting, empty state
    - `views/item.js`: verdict card with the note, price strip with progress bar, Option cards (expand for details, store name next to a button that opens the link in a new tab with `rel="noopener noreferrer"`), requirements, recommendation last, edit, remove with confirmation, research button with progress lines, stale and language notes, mark as purchased
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 5.1, 5.2, 5.9, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9, 6.10, 7.8, 9.1, 12.7, 13.1, 13.3, 13.4, 13.6_
  - [x] 8.4 Build the Purchases and Watch screens
    - `views/purchases.js`: list, yearly totals, search, store filter, correct and delete with confirmation, mark-as-purchased form with pre-filled values
    - `views/watch.js`: the "coming later" message and items with their last report date
    - _Requirements: 9.2, 9.3, 9.5, 9.6, 9.7, 9.9, 11.4, 14.7_
  - [x] 8.5 Build the Assistant screen
    - `views/assistant.js`: chat with context chips, suggested questions, history sent with each question, a "Research now" button when the assistant suggests it, opens with the item as context when started from an item
    - _Requirements: 10.1, 10.2, 10.3, 10.6, 10.8, 14.7_
  - [x] 8.6 Write smoke tests for the front end files
    - No `innerHTML` with data in the static JS, every `target="_blank"` has `rel="noopener noreferrer"`, the palette text and background colours have a contrast ratio of at least 4.5, `index.html` has the five tabs in order, the Watch view and the Add view exist
    - _Requirements: 11.1, 13.5, 14.5, 15.5_

- [x] 9. README and final check
  - Update the README: how to start the dashboard (`uv run python -m shopping_agent.web`), what each screen does, the new settings and data files, and a short manual checklist for your own browser (phone-width window, keyboard, one real research in English and Norwegian, the chat, mark as purchased)
  - Run `uv run pytest` (all tests, old and new), start the server and call the main routes with `curl`, then stop the server
  - _Requirements: 1.1, 15.7, 15.8_

## Task Dependency Graph

```json
{
"waves": [
  { "id": 0, "tasks": ["1"] },
  { "id": 1, "tasks": ["2.1", "2.2", "2.4", "5.1"] },
  { "id": 2, "tasks": ["2.3", "2.5", "2.6", "3.1", "5.2"] },
  { "id": 3, "tasks": ["3.2", "3.3", "3.4"] },
  { "id": 4, "tasks": ["3.5", "3.6", "3.7", "3.8"] },
  { "id": 5, "tasks": ["4"] },
  { "id": 6, "tasks": ["6.1"] },
  { "id": 7, "tasks": ["6.2", "6.5", "6.6", "6.7"] },
  { "id": 8, "tasks": ["6.3", "6.4", "6.8"] },
  { "id": 9, "tasks": ["7"] },
  { "id": 10, "tasks": ["8.1"] },
  { "id": 11, "tasks": ["8.2", "8.3", "8.4", "8.5"] },
  { "id": 12, "tasks": ["8.6"] },
  { "id": 13, "tasks": ["9"] }
]
}
```
