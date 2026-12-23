# Design Document

## Overview

The dashboard is a small web app that runs on your own computer. You start it with one command and open `http://127.0.0.1:8000` in your browser. It reuses the research engine, wishlist file, validation and texts from the terminal MVP.

It has two parts:

1. **Back end (Python, FastAPI).** It reads and writes the local JSON files, runs research in the background and calls Claude on Bedrock. It calculates every number the screens show (verdicts, budget fit, totals).
2. **Front end (plain HTML, CSS and JavaScript).** It draws the screens. It has no build step and no `npm`. The browser asks the back end for data as JSON.

### Key decisions (and why)

| Decision | Choice | Why, in simple words |
|---|---|---|
| Web framework | FastAPI + uvicorn | Small, popular, easy to read, same language as the rest. |
| Front end | One page with plain JavaScript modules and a hash router (`#/home`, `#/item/…`) | No tools to install. A reload keeps the screen (Req 11.5). |
| Who does maths | Python code (`verdict.py`, `summary.py`) | The AI can be wrong, code cannot. Same idea as `budget_fit`. |
| Showing text from the web | Front end uses `textContent`, never `innerHTML` with data | Page text from shops can contain tricks. This keeps them harmless (Req 15.5). |
| Research in the browser | A background thread plus a status endpoint the page asks every 2 seconds | Simple, works on every browser, lets you leave the screen (Req 5.3). |
| Chat | A second small Strands agent with **no tools**. It gets your saved data in the prompt | It cannot browse or buy, so it can only use saved facts (Req 10.5, 10.10). |
| Storage | More JSON files in the `data` folder, behind small store classes | Same style as the wishlist. A database can replace them later (Req 15.2). |
| Safety on your computer | Listens on `127.0.0.1` only, rejects requests whose `Origin` or `Host` is not local | Other websites open in your browser cannot talk to the app. |

### Keeping the door open for later

- Each report is saved with its creation time and currency. Price history later means keeping old reports instead of replacing them.
- The Watch tab already lists items with their last report date. A daily job can fill it later.
- A purchase has room for a receipt id later (`receipt: null`).
- The API is plain JSON, so a mobile app or an AgentCore deployment can reuse it.

## Architecture

```mermaid
flowchart TD
    Browser([Browser: HTML, CSS, JS]) -->|JSON over http, 127.0.0.1| API[web/app.py<br/>FastAPI routes]
    API --> Summary[summary.py<br/>home data, worth a look]
    API --> Verdict[verdict.py<br/>verdict, progress, stale]
    API --> Stores[stores: WishlistStore,<br/>ReportStore, PurchaseStore]
    Stores <--> Files[(data/*.json)]
    API --> Jobs[web/jobs.py<br/>one research job at a time]
    Jobs --> Engine[research.py<br/>existing Research_Engine]
    Engine --> Bedrock[[Claude on Bedrock]]
    Engine --> Web[[Store pages, free search]]
    API --> Chat[web/chat.py<br/>no-tool chat agent]
    Chat --> Bedrock
    API --> Texts[texts.py + ui_texts.py<br/>English and Norwegian]
```

## Project Files (new or changed)

```text
src/shopping_agent/
├── verdict.py            # NEW: verdict, progress ratio, staleness (pure functions)
├── summary.py            # NEW: home summary, worth-a-look list, sorting, totals
├── report_store.py       # NEW: ReportStore (data/reports.json)
├── purchase_store.py     # NEW: PurchaseStore (data/purchases.json) and validation
├── jsonio.py             # NEW: tiny helper: read json, write json safely (temp file + replace)
├── ui_texts.py           # NEW: UI words in English and Norwegian (EN_UI, NO_UI)
├── wishlist_store.py     # CHANGED: update(), remove(), set_status()
├── models.py             # CHANGED: WishlistItem.status may be "active" or "purchased"
└── web/
    ├── __init__.py
    ├── app.py            # FastAPI app factory: builds the stores, adds security, includes the routers
    ├── routes_wishlist.py  # items and item detail (router)
    ├── routes_research.py  # start research and job status (router)
    ├── routes_purchases.py # purchases, home, watch (router)
    ├── routes_misc.py      # language, texts, chat (router)
    ├── jobs.py           # background research job (one at a time)
    ├── chat.py           # chat agent and context builder
    ├── security.py       # Origin/Host check
    ├── __main__.py       # `python -m shopping_agent.web` starts the server
    └── static/
        ├── index.html
        ├── style.css
        ├── app.js        # router, nav bar, language switch
        ├── api.js        # fetch helpers with error handling
        ├── i18n.js       # loads texts for the current language
        ├── dom.js        # safe helpers: el(tag, text), no innerHTML with data
        └── views/        # home.js wishlist.js item.js add.js purchases.js watch.js assistant.js
tests/                    # new tests for the files above
```

New packages: `fastapi`, `uvicorn`. `httpx` (already installed) is used by FastAPI's test client.

Start command: `uv run python -m shopping_agent.web` (also `uv run shopping-agent-web`).

## Components and Interfaces

### jsonio.py

```python
def read_json(path: Path, default) -> object      # missing file -> default; bad JSON -> JsonFileError
def write_json(path: Path, data: object) -> None  # write temp file, then os.replace; creates the folder
```

### Changes to WishlistStore (`wishlist_store.py`)

```python
def update(self, item_id: str, **fields) -> WishlistItem   # only name, link, budget, requirements, priority, timeline
def remove(self, item_id: str) -> None
def set_status(self, item_id: str, status: Literal["active", "purchased"]) -> WishlistItem
def get_by_id(self, item_id: str) -> WishlistItem
```

The terminal still uses numbers (`get(number)`), so it does not change.

### report_store.py

```python
class SavedReport(BaseModel):
    item_id: str
    created_at: str              # "2026-12-20 21:19", local time
    language: str                # "en" or "no", the language the report was written in
    cut_short: bool
    result: ResearchResult       # includes price_confirmed and price_checked_at set by the program

class ReportStore:
    def get(self, item_id) -> SavedReport | None
    def save(self, report: SavedReport) -> None      # replaces the old report for that item
    def all(self) -> dict[str, SavedReport]
    def remove(self, item_id) -> None
```

File: `data/reports.json` = `{"version": 1, "reports": {"<item id>": {…}}}`.

### purchase_store.py

```python
class PurchaseRecord(BaseModel):
    id: str
    item_id: str
    product_name: str            # copied from the item when saved
    store_name: str
    price: float                 # greater than 0
    currency: str = "NOK"
    purchased_on: str            # "2026-12-20" (ISO date)
    receipt: str | None = None   # for a later version
    created_at: str

def validate_purchase(store_name: str, price: str | float, purchased_on: str) -> tuple[str, float, str]
    # raises ValueError with a field name: price > 0, date is a real date and not in the future

class PurchaseStore:
    def add(...) -> PurchaseRecord
    def update(record_id, **fields) -> PurchaseRecord
    def remove(record_id) -> PurchaseRecord
    def all() -> list[PurchaseRecord]
```

File: `data/purchases.json` = `{"version": 1, "purchases": [...]}`.

### verdict.py (pure functions)

```python
Verdict = Literal["good_moment", "at_budget", "close", "wait", "not_researched"]

@dataclass
class VerdictInfo:
    verdict: Verdict
    icon: str                    # "★", "✓", "≈", "…", "○"  (word comes from ui_texts)
    best_price: float | None     # lowest confirmed price
    best_option_index: int | None
    reason_key: str              # key in ui_texts, for example "reason_good_moment"
    reason_values: dict          # numbers for the placeholders, for example {"percent": 18}
    progress: float              # 0..1, = min(1, budget / best_price), 0 if no price

def confirmed_prices(result: ResearchResult) -> list[tuple[int, float]]
    # uses report.effective_price: None and unconfirmed prices are left out

def compute_verdict(report: SavedReport | None, budget: float) -> VerdictInfo
    # no report              -> not_researched
    # no confirmed price     -> wait, reason "no price could be confirmed"
    # best <= 0.85 * budget  -> good_moment
    # best <= budget         -> at_budget
    # best <= 1.10 * budget  -> close
    # otherwise              -> wait

def report_age_days(created_at: str, now: datetime) -> int
def is_stale(created_at: str, now: datetime) -> bool      # older than 3 days
```

Reason texts never talk about the future ("will fall"). They say what the numbers are now.

### summary.py

```python
def planning_items(items, reports, now, limit=3) -> list[dict]      # active items, High priority first, then newest
def worth_a_look(items, reports) -> list[dict]
    # an active item is worth a look when some option has a confirmed price <= budget
    # sort: priority High > Medium > Low, then the bigger discount (1 - price/budget) first
    # each entry: item id, name, option index, option name, store name, price, discount percent
def purchased_summary(purchases, today, limit=3) -> dict           # {"recent": [...], "year_total": float, "year": int}
def home_summary(items, reports, purchases, now) -> dict
def purchases_view(purchases, search="", store="") -> dict         # newest first, per-year totals, filters
```

### web/jobs.py

```python
class ResearchJobs:
    def start(item_id) -> JobStatus            # raises JobBusy if one is running
    def status() -> JobStatus                  # state: idle | running | done | failed
    # JobStatus: item_id, state, progress_lines, started_at, finished_at, error
```

The job runs in one background thread:

1. Build a `ResearchBudget` from the same settings as the terminal. Its `on_progress` adds a line to `progress_lines`.
2. Call `research_item(item, agent)`. The agent is built once and reused.
3. On success: save a `SavedReport` (with `cut_short` from the budget and the current language). On failure: keep the old report and store the error message.

`research_item` today is the same function the terminal uses. The language is the app's current language when the job starts.

### web/chat.py

```python
class ChatAnswer(BaseModel):
    answer: str
    suggest_research_item_id: str | None = None     # the page shows a "Research now" button, nothing starts by itself

def build_context(items, reports, purchases, focus_item_id: str | None) -> str
    # compact text: items with budget, verdict, options with confirmed prices and store names; purchases
def answer_question(question, history, focus_item_id, agent) -> ChatAnswer
```

The chat agent is a Strands `Agent` with the model from the settings and `tools=[]`. Its system prompt says: answer only from the saved data, say "I do not know" when the data does not show it, never invent prices or links, answer in the current language, never promise future prices. History is sent by the browser (last 10 messages) so the server stays simple.

### web/security.py

A small middleware: for every request, the `Host` header must be `127.0.0.1` or `localhost` (with the port), and if an `Origin` header is present it must be local too. Otherwise the answer is `403`. This blocks other websites and DNS tricks from using your running app.

### API routes (`web/app.py` and the `routes_*.py` routers)

`app.py` creates the app and the stores once and gives them to the routers, so each router file stays short. All answers are JSON. Errors have the shape `{"error": {"code": "...", "message": "...", "fields": {"budget": "..."}}}` with the message in the current language.

| Route | What it does | Req |
|---|---|---|
| `GET /api/home` | Home summary: worth a look, planning, purchased | 2 |
| `GET /api/wishlist?sort=priority\|created` | Items with verdict and best price | 4.1, 4.2 |
| `POST /api/wishlist` | Add an item (same validation as terminal) | 3 |
| `GET /api/wishlist/{id}` | One item with saved report, verdict, option cards, stale flag, language note | 6, 13 |
| `PUT /api/wishlist/{id}` | Edit an item | 4.4 |
| `DELETE /api/wishlist/{id}` | Remove an item and its saved report | 4.5 |
| `POST /api/wishlist/{id}/research` | Start a research job; `409` if one is running | 5.1, 5.4 |
| `GET /api/research/status` | Job state, progress lines, error | 5.2, 5.6 |
| `POST /api/wishlist/{id}/purchase` | Mark as purchased (prefill with `GET …/purchase-defaults`) | 9.2, 9.4 |
| `GET /api/purchases?q=&store=` | Purchases, totals, filters | 9.5, 9.6 |
| `PUT /api/purchases/{id}` / `DELETE` | Correct or remove (item goes back to active) | 9.7 |
| `GET /api/watch` | Items with last report date | 11.4 |
| `POST /api/chat` | Question, history, optional item id | 10 |
| `GET /api/texts?lang=` | UI texts for one language | 12.1 |
| `GET/PUT /api/language` | Read or set language (saved in `preferences.json`) | 12.2, 12.4 |

`GET /api/wishlist/{id}` returns, for every option, a ready-to-show block: `name`, `is_original`, `price_display` (`"7 670 kr"` or `null`), `price_label` (`{"kind": "checked", "at": "2026-12-20 21:19"}` or `{"kind": "not_confirmed"}`), `budget_fit`, `store_name`, `store_link`, `pros`, `cons`, `why_consider`, `better_value`, `stock_status`, `delivery_info`. The page only draws it.

### Front end

- `app.js` reads `location.hash`, picks a view, and draws the nav bar (bottom on narrow screens, side on wide screens, by CSS).
- `dom.js` has `el(tag, {class, text, attrs}, children)`. It sets text with `textContent` only. There is no `innerHTML` anywhere.
- Store links are created with `target="_blank"` and `rel="noopener noreferrer"`, and only `http(s)` links are used.
- `i18n.js` loads `/api/texts`, and `t(key, values)` returns a text. Changing language reloads the texts and redraws the current view; form values stay because the form view keeps them in memory.
- Pages show a loading text while a request runs, and an error box with a "Try again" button when it fails.
- While a job is running, a small banner shows on every screen with the latest progress line. It asks `/api/research/status` every 2 seconds, and shows "Research for X is done. See result" when the job finishes.

### Look and feel (`style.css`)

CSS variables: background `#F7F6F3`, cards white, text `#111827`, grey `#4B5563`, accent teal `#0F766E`. Status colours: green (good moment, at budget), amber (close, stale), blue (alternative or info), grey (wait, not researched). Red is only for error messages. Buttons and tabs are at least 44 px high. A visible focus outline is on every control. Every icon-only button has an `aria-label`.

### ui_texts.py

Two dictionaries `EN_UI` and `NO_UI` with the same keys and placeholders for everything the UI says (tab names, section titles, verdict words and reasons, empty states, form labels and errors, loading text, price labels, banners, chat suggestions). Words that already exist in `texts.py` (priority and timeline words, price format, "prices may have changed") are reused through `/api/texts`.

## Data Models

Two new data files are added. The wishlist file keeps its format, and its items may now have the status `purchased`.

`reports.json`:

```json
{"version": 1, "reports": {"<item id>": {
  "item_id": "…", "created_at": "2026-12-20 21:19", "language": "en", "cut_short": false,
  "result": {"options": [ … ], "shortfall_note": null, "recommended_index": 0, "recommendation": "…"}}}}
```

`purchases.json`:

```json
{"version": 1, "purchases": [{"id": "…", "item_id": "…", "product_name": "Bambu Lab P2S Combo",
  "store_name": "inkClub", "price": 7669.9, "currency": "NOK", "purchased_on": "2026-12-20",
  "receipt": null, "created_at": "2026-12-20 22:00"}]}
```

## Error Handling

| Problem | What the user sees | Requirement |
|---|---|---|
| Invalid form value | Message next to that field, other values kept (API returns `fields`) | 3.3 |
| A research job is already running | Message "Research for X is already running" | 5.4 |
| Research fails | The engine's message on the item page, old report kept | 5.7 |
| Research cut short | Note on the report | 5.9 |
| Bedrock login or model access problem | The same help text as the terminal | 10.9 |
| A JSON file is broken | Clear error in the page, file untouched, other screens work | 4.6 |
| Request fails (server stopped) | Error box with "Try again" | 14.9 |
| Request from another website | `403` | 1.2 |
| Missing setting at start | Name of the setting, program exits | 1.5 |

## Testing Strategy

- **Property tests** (`pytest` + `hypothesis`, at least 100 examples) for pure logic: verdicts, worth-a-look, summaries, stores, validation parity, staleness, text completeness.
- **API example tests** with FastAPI's `TestClient`, a temporary data folder, a fake research engine and a fake chat model. They never call Bedrock or the internet.
- **Smoke tests** that read files: no `innerHTML` in the static JS, `target="_blank"` links have `rel="noopener noreferrer"`, palette contrast is at least 4.5:1.
- **Existing tests** (103) must keep passing, so the terminal app is unchanged.
- **Manual run** for what needs a real browser, AWS and the internet: the look on a phone-width window, keyboard use, one real research from the page in English and Norwegian, and the chat answers. A short checklist goes in the README.

Each property test has the comment `# Feature: shopping-dashboard-ui, Property N: …`.

## Correctness Properties

### Property 1: Verdict follows the rules

*For any* budget greater than zero and any saved report, `compute_verdict` returns `not_researched` when there is no report; `wait` with the "no price could be confirmed" reason when no option has a confirmed price; otherwise it uses the lowest confirmed price `p`: `good_moment` when `p <= 0.85 × budget`, `at_budget` when `p <= budget`, `close` when `p <= 1.10 × budget`, and `wait` above that. Options with a price that is not confirmed are never used. The progress value is always between 0 and 1.

**Validates: Requirements 6.3, 6.11, 7.1, 7.2, 7.3, 7.4, 7.5, 7.6**

### Property 2: Worth a look selection and order

*For any* wishlist, reports and purchases, an item is listed exactly when it is active and some option has a confirmed price less than or equal to its budget. The list is sorted by priority (High, Medium, Low) and then by the bigger discount first. Every entry names an option that fits the budget.

**Validates: Requirements 2.3, 8.1, 8.2, 8.3, 8.4**

### Property 3: Home summary limits and totals

*For any* wishlist and purchases, the planning list has at most 3 active items with name, budget and verdict; the purchased list has at most 3 records, newest first; and the yearly total equals the sum of the prices of the purchases made in the current year.

**Validates: Requirements 2.2, 2.5, 9.5**

### Property 4: Saved reports round trip

*For any* valid research result, saving it for an item and loading it from a new store returns an equal result with its currency, creation time and language. Saving a second report for the same item replaces the first and leaves other items unchanged.

**Validates: Requirements 5.5, 5.10, 15.3**

### Property 5: Purchases round trip and effects

*For any* valid purchase, saving it stores an equal record, sets the item to purchased, and removes it from the worth-a-look list. Deleting the record sets the item back to active.

**Validates: Requirements 8.4, 9.4, 9.7, 15.3**

### Property 6: Purchase input is validated

*For any* store name, price and date input, `validate_purchase` accepts it only when the store name has a non-space character, the price is a number greater than zero, and the date is a real date that is not in the future. Everything else raises a `ValueError` that names the field.

**Validates: Requirements 9.3**

### Property 7: Purchases view filters, order and totals

*For any* purchases, search text and store filter, every returned record matches both (case-insensitive), records are newest first, and the totals per year equal the sum of the returned records of that year.

**Validates: Requirements 9.5, 9.6**

### Property 8: The API validates like the terminal

*For any* name, link, budget, Priority and Timeline text, the API accepts a new or edited item exactly when the terminal validators accept the same values, and a rejected request names the invalid fields and changes nothing in the file.

**Validates: Requirements 3.2, 4.4, 15.6**

### Property 9: Option blocks show only confirmed prices with labels

*For any* saved report, every option block in the item answer has all the fields of the comparison; `price_display` is empty exactly when the price is unknown or not confirmed; every shown price has a label with its check time; and `budget_fit` equals the result of `budget_fit` on the confirmed price.

**Validates: Requirements 6.4, 6.8, 6.9, 13.1, 13.2**

### Property 10: Reports go stale after 3 days

*For any* report time and current time, `is_stale` is true exactly when the report is more than 3 days old, and `report_age_days` is never negative.

**Validates: Requirements 13.3**

### Property 11: Sorting the wishlist

*For any* wishlist, sorting by priority puts High before Medium before Low, and items of equal priority keep newest first; sorting by creation time is newest first.

**Validates: Requirements 4.2**

### Property 12: UI texts exist in both languages

*For every* key in the English UI texts, the Norwegian UI texts have the same key with the same `{placeholders}`, and the other way round.

**Validates: Requirements 12.1**

## Requirement Coverage Notes

- **Example tests (API with fakes):** 1.1, 1.2, 1.3, 1.6, 2.1, 2.8, 3.3, 3.4, 4.1, 4.5, 5.2, 5.3, 5.4, 5.7, 5.8, 5.9, 6.6, 7.8, 9.2, 9.7, 9.8, 10.1, 10.3, 10.4, 10.6, 10.7, 10.9, 10.10, 11.4, 12.4, 12.5, 12.6, 12.7, 15.8.
- **Edge-case tests:** 1.5, 2.4, 2.6, 4.6.
- **Smoke tests on files:** 14.5, 15.5.
- **Manual run (browser, AWS, internet):** 2.7, 3.1, 3.5, 4.3, 5.1, 5.6, 6.1, 6.2, 6.5, 6.7, 9.1, 9.9, 10.2, 10.5, 10.8, 11.1, 11.2, 11.3, 11.5, 12.2, 12.3, 13.4, 13.5, 13.6, 14.1 to 14.4, 14.6 to 14.9.
- **By reading the project:** 1.4, 7.7, 15.1, 15.2, 15.4, 15.7.
