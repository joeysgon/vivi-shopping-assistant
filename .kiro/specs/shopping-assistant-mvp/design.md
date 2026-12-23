# Design Document

## Overview

The MVP is a small Python program that runs in your terminal. You chat with it by typing commands. It has three jobs:

1. Keep a wishlist in a local JSON file.
2. Ask an AI agent (Strands Agents SDK + Claude on Amazon Bedrock, region eu-central-1) to research one wishlist item.
3. Print a clear comparison and a short recommendation.

### Key decisions (and why)

| Decision | Choice | Why, in simple words |
|---|---|---|
| Web search | `ddgs` Python package (DuckDuckGo and other public engines) | Free, no account, no API key. If it is not good enough later, I will ask you before adding any paid service (Req 9). |
| Reading a product page | `httpx` + `beautifulsoup4` to turn a page into plain text | Small, free, well known. |
| Agent output | The agent must return a typed result (a Pydantic model), not free text | The program can then check the result and calculate "fits budget" itself. The AI is not trusted to do maths. |
| Budget fit | Calculated by normal Python code | A simple rule (`price <= budget`) is always correct. An AI can make mistakes. |
| Checking the AI's answer | A `validate_report` function checks rules (3+ alternatives, recommendation rules). If it fails, the agent gets one retry with the problems listed | Catches mistakes without a complicated system. |
| Storage | One JSON file behind a small `WishlistStore` class | Simple now. The class can be swapped for a database later (Req 11.3). |
| Settings | `python-dotenv` reads `.env` | Keeps secrets out of code (Req 10). |
| Tests | `pytest` + `hypothesis` for property tests | Hypothesis creates many random inputs automatically. |

### Keeping the door open for later versions

Later features are NOT built, but these small choices prepare for them:

- Every price has a `currency` field, default `"NOK"` (Req 11.6).
- Every Wishlist_Item has a `status` field, starting at `active`. Later, `purchased` can be added and a daily job can monitor only `active` items.
- Every price has a check time, so price history can be added later by saving one more row each day.
- Tools are passed into the agent as a list, so a manual-search or YouTube tool can be added later (Req 11.4).
- The research function takes a wishlist item and returns a result. A daily job, a notification step or an AgentCore app can call the same function later.
- All user-facing text lives in `texts.py`, so a Norwegian version can be added later (Req 11.7).

## Architecture

```mermaid
flowchart TD
    User([You in the terminal]) --> Chat[main.py<br/>Chat_Interface]
    Chat --> Store[wishlist_store.py<br/>Wishlist_Store]
    Store <--> File[(wishlist.json)]
    Chat --> Research[research.py<br/>Research_Agent]
    Research --> Bedrock[[Claude on Amazon Bedrock<br/>eu-central-1]]
    Research --> Tools[tools.py<br/>search_web and read_page]
    Tools --> DDG[[ddgs free web search]]
    Tools --> Shops[[Norwegian shop pages]]
    Research --> Report[report.py<br/>budget fit, validation, printing]
    Report --> Chat
    Config[config.py<br/>reads .env] --> Research
    Config --> Chat
```

### What happens when you type `research 1`

1. `main.py` loads the wishlist and finds item number 1.
2. `research.py` builds a prompt with the item's name, link, budget and requirements.
3. The agent calls `read_page` on your product link, then `search_web` several times to find Norwegian stores and alternatives.
4. The agent returns a `ResearchResult` (a list of options plus a recommendation).
5. `report.py` checks the result. If something is wrong, the agent gets one retry with the problems listed.
6. `report.py` calculates "fits budget" for every option and prints the report.

## Project Files

```text
shopping-agent/
├── pyproject.toml          # uv project file, lists the packages
├── .env.example            # shows the setting names, NO real values
├── .env                    # your real settings (NOT in git)
├── .gitignore              # includes .env and data/wishlist.json
├── README.md               # how to set up and run
├── data/wishlist.json      # created on first save
├── src/shopping_agent/
│   ├── main.py             # terminal chat loop and commands
│   ├── config.py           # reads .env, checks required settings
│   ├── models.py           # data shapes (WishlistItem, Option, ResearchResult)
│   ├── validation.py       # checks name, link, budget, priority, timeline
│   ├── wishlist_store.py   # save and load the JSON file
│   ├── tools.py            # search_web and read_page (Strands tools)
│   ├── research.py         # builds the agent and runs the research
│   ├── report.py           # budget fit, validate_report, print report
│   └── texts.py            # all messages shown to the user
└── tests/                  # pytest and hypothesis tests
```

## Components and Interfaces

### config.py (Req 8.4, 10.1, 10.5)

```python
@dataclass
class Settings:
    aws_region: str        # fixed default "eu-central-1"
    model_id: str          # from BEDROCK_MODEL_ID, documented default
    wishlist_path: Path    # from WISHLIST_PATH, default data/wishlist.json

def load_settings() -> Settings:
    """Read .env. Raise MissingSettingError(name) if a required setting is missing."""
```

Our code never reads AWS keys itself. The AWS SDK (boto3) finds the credentials on its own, from `AWS_PROFILE` or the standard AWS variables, which you can put in `.env`. There are no required settings beyond these, so `load_settings` raises `MissingSettingError` only for a setting the code truly needs. If Bedrock rejects the call because of missing credentials or model access, the program prints a message explaining what to check (Req 8.5). The default model id is written in `.env.example` and the README, and is confirmed against the Bedrock console when the code is written.

### validation.py (Req 1.4 to 1.6, 1.11)

```python
def validate_name(text: str) -> str          # strips spaces, rejects empty
def validate_link(text: str) -> str          # only http/https with a host
def validate_budget(text: str) -> float      # a number greater than 0
def validate_priority(text: str) -> str      # Low, Medium, High
def validate_timeline(text: str) -> str      # ASAP, within 3 months, within 6 months, no rush
# Each raises ValueError with a friendly message on bad input.
```

### wishlist_store.py (Req 2, 11.3)

```python
class WishlistStore:
    def __init__(self, path: Path): ...
    def load(self) -> list[WishlistItem]    # missing file -> []; bad JSON -> WishlistFileError, file untouched
    def add(self, item_data) -> WishlistItem  # creates id (uuid4), status "active", saves
    def get(self, number: int) -> WishlistItem
```

Saving writes to a temporary file first and then replaces the real file, so a crash cannot leave a half-written wishlist.

### tools.py (Req 4.2, 4.3, 9, 11.4)

```python
@tool
def search_web(query: str) -> str:
    """Search the web (free, ddgs). Returns title, link and snippet for up to 8 results.
    On error or no results, returns a short message instead of raising (Req 9.3)."""

@tool
def read_page(url: str) -> str:
    """Download a web page and return its text (cut to a safe length).
    Only http/https. On error returns a short message."""
```

`read_page` only reads pages. No tool can buy anything or send anything (Req 11.8).

### research.py (Req 4, 8)

```python
def build_agent(settings: Settings, tools: list) -> Agent:
    """Strands Agent using BedrockModel(model_id=..., region_name="eu-central-1")."""

def research_item(item: WishlistItem, agent: Agent) -> ResearchResult:
    """Run the agent, validate, retry once if needed. Raises ResearchError on failure."""
```

The system prompt tells the agent to:

- read the product link first and note the product's specifications;
- search for Norwegian stores and price sites first (Prisjakt, PriceRunner, Elkjøp, Power, Komplett, NetOnNet, IKEA, JYSK);
- return the original product plus at least 3 alternatives sold in Norway;
- never include an alternative that fails an essential requirement;
- never invent a price, stock status, discount, specification or link, and use only what it read on a page;
- set `price` to `null` when no NOK price was found;
- record when it read each price;
- explain for each alternative why it is worth considering and whether it is better value;
- if fewer than 3 suitable alternatives exist, say so in `shortfall_note`;
- finish with a recommendation of at most 5 sentences, choosing one option by its index.

The result is requested with Strands' structured output feature, so the agent must fill the `ResearchResult` shape. The exact call (`structured_output_model` or `structured_output`) depends on the installed Strands version, and is checked against the current docs when the code is written.

### report.py (Req 5, 6)

```python
def budget_fit(price: float | None, budget: float) -> Literal["yes", "no", "unknown"]
def validate_report(result: ResearchResult, budget: float) -> list[str]   # list of problems, [] if OK
def render_report(result: ResearchResult, item: WishlistItem) -> str      # text to print
```

`validate_report` checks:

1. exactly one option has `is_original = true`;
2. there are at least 3 alternatives, or `shortfall_note` is filled;
3. `recommended_index` points to a real option;
4. the recommendation has at most 5 sentences;
5. if any option fits the budget, the recommended option fits the budget;
6. if no option fits and prices are known, the recommended option has the lowest price and the recommendation says that nothing fits the budget;
7. every alternative has `why_consider` and `better_value` filled.

`render_report` prints each option in the same layout, shows "fits budget: yes / no / unknown" (calculated by `budget_fit`), shows the price check time, shows a note that prices may have changed, and ends with the recommendation.

### main.py (Req 1, 3, 7)

Commands: `add`, `list`, `research <number>`, `help`, `quit`. The loop reads a line, runs the command and catches errors so the program never closes by accident (Req 7.5). While the agent works, it prints "Researching... this can take a minute." (Req 4.8).

## Data Models

```python
class WishlistItem(BaseModel):
    id: str                      # uuid4 text
    name: str
    link: str                    # http or https
    budget: float                # amount, greater than 0
    currency: str = "NOK"
    requirements: str = ""
    priority: Literal["Low", "Medium", "High"] = "Medium"
    timeline: Literal["ASAP", "within 3 months", "within 6 months", "no rush"] = "no rush"
    status: Literal["active"] = "active"   # more values later (for example "purchased")
    created_at: str              # ISO date and time

class Option(BaseModel):
    name: str
    is_original: bool
    price: float | None          # None means unknown
    currency: str = "NOK"
    store_name: str
    store_link: str
    price_checked_at: str | None
    stock_status: str | None
    delivery_info: str | None
    pros: list[str]
    cons: list[str]
    why_consider: str | None     # required for alternatives
    better_value: bool | None    # required for alternatives

class ResearchResult(BaseModel):
    options: list[Option]        # original first, then alternatives
    shortfall_note: str | None
    recommended_index: int
    recommendation: str          # at most 5 sentences
```

`wishlist.json` looks like this:

```json
{
  "version": 1,
  "items": [
    {"id": "…", "name": "Sony TV", "link": "https://…", "budget": 8000.0,
     "currency": "NOK", "requirements": "55 inch, HDMI 2.1", "priority": "High",
     "timeline": "within 3 months", "status": "active", "created_at": "2026-12-19T10:00:00"}
  ]
}
```

The `version` field makes later file changes safe.

## Update 1: Store pages, confirmed prices and two languages

The first live run showed three problems:

1. Links went to Prisjakt, a comparison site, and not to the store where the user can buy.
2. One price did not match the store page.
3. The "price checked" time was invented by the AI.

The user also wants English and Norwegian.

The fix follows the same idea as `budget_fit`: **the program checks facts, the AI does not get trusted for them.**

### How the program checks links and prices

```mermaid
flowchart LR
    A[research_item starts] --> B[page_log.clear]
    B --> C[Agent runs<br/>read_page records every page]
    C --> D[verify.check_options<br/>uses page_log]
    D --> E[validate_report]
    E -->|problems| F[one retry with problems listed]
    E -->|ok| G[render_report]
    F --> D
```

**Page log (`tools.py`).** A small `PageLog` object stores one `PageRecord` per page that `read_page` downloads:

```python
@dataclass
class PageRecord:
    url: str            # address the agent asked for
    final_url: str      # address after redirects
    text: str           # FULL page text (not cut to 8000 characters)
    fetched_at: str     # local time when it was downloaded, "2026-12-20 14:05"

class PageLog:
    def clear(self) -> None
    def record(self, record: PageRecord) -> None
    def find(self, url: str) -> PageRecord | None   # matches url or final_url

page_log = PageLog()   # one shared log; research_item clears it at the start
```

`_download` returns both the HTML and the final address, so redirects (like the affiliate link the user pasted) are matched.

**Store page checks (`verify.py`, new file).**

```python
COMPARISON_SITES = ("prisjakt.no", "pricerunner.no", "pricerunner.com", "pricerunner.se",
                    "pricerunner.dk", "kelkoo.no", "idealo.no", "prisguide.no",
                    "google.com", "google.no", "bing.com", "duckduckgo.com")

def normalize_url(url: str) -> str
    # lower-case host without "www.", path without trailing "/", no query or fragment

def is_comparison_site(url: str) -> bool
    # True when the host is, or ends with ".", one of COMPARISON_SITES

def price_on_page(price: float, text: str) -> bool
    # True when the whole-krone price is written in the text in a common format:
    # "7670", "7 670", "7\u00a0670", "7.670", "7 670,-", "7 670,00", "7670 kr"

def check_options(result: ResearchResult, log: PageLog) -> list[str]
    # Changes result in place and returns problems:
    # - store_link on a comparison site      -> problem
    # - store_link never read in this run    -> problem
    # - otherwise price_checked_at = record.fetched_at (always overwritten)
    # - price given but not on the page      -> price_confirmed = False
    # - price found on the page              -> price_confirmed = True
```

Pages that build their price with JavaScript may not show it in plain text. Then the price is shown as unknown. This is safe and honest, and it is noted in the README.

**Models.** `Option` gets one program-owned field:

```python
price_confirmed: bool | None = None   # set by verify.py, never by the AI
```

The system prompt tells the AI to leave `price_checked_at` and `price_confirmed` empty. The program overwrites both anyway.

**Report.** When `price_confirmed` is False, the price line shows "unknown (could not be confirmed on the store page)". `budget_fit` then gets `None`, so Budget_Fit is unknown. `validate_report` uses the same "effective price" (None when not confirmed).

**Prompt changes (`research.py`).**

- Use Prisjakt and PriceRunner only to find which stores sell the product.
- Then open the store's own product page with `read_page`, and take the price from that page.
- `store_link` must be that store page, never a comparison site.

### Two languages

**`texts.py`.** All texts move into two dictionaries, `EN` and `NO`, with the same keys. The file keeps the names used today (`texts.WELCOME`, `texts.item_added(...)`), so other files and tests do not change. A module-level `__getattr__` looks the name up in the current language. Helper functions read the current language too.

```python
LANGUAGES = ("en", "no")
def set_language(code: str) -> None      # raises ValueError for other codes
def get_language() -> str
```

**Setting and saving the choice.**

- `.env` gets `LANGUAGE=en` (allowed: `en`, `no`). `config.Settings` gets `language: str`.
- The user's choice is saved in `preferences.json`, next to the wishlist file: `{"version": 1, "language": "no"}`.
- On start, the saved choice wins over `.env`. A missing or broken preferences file is ignored and `.env` is used.

**Chat.** A new command `language en` or `language no`. Command words (`add`, `list`, `research`, `help`, `quit`, `language`) are the same in both languages. The Norwegian help text explains them in Norwegian.

**Priority and timeline.** They are stored in one fixed English form, as today. Input accepts both languages:

| Stored | Norwegian input and display |
|---|---|
| Low / Medium / High | Lav / Middels / Høy |
| ASAP | Snarest |
| within 3 months | innen 3 måneder |
| within 6 months | innen 6 måneder |
| no rush | ingen hast |

**AI answers.** The language goes into the user prompt for each run, not into the system prompt, so a switch takes effect on the next `research` without rebuilding the agent:

- English: "Write all text in English. Keep product and store names as they are."
- Norwegian: "Skriv all tekst på norsk (bokmål). Behold produkt- og butikknavn som de er."

**Report checks in Norwegian.** `says_nothing_fits` also accepts "budsjett" together with "ingen", "ingenting" or "over". The labels "yes / no / unknown" show as "ja / nei / ukjent" in Norwegian. The budget maths does not change.

### Files touched by Update 1

| File | Change |
|---|---|
| `tools.py` | `PageRecord`, `PageLog`, `page_log`; `read_page` records full text and final address |
| `verify.py` (new) | comparison sites, `normalize_url`, `price_on_page`, `check_options` |
| `models.py` | `Option.price_confirmed` |
| `research.py` | prompt changes, language line, clear log, run `check_options` before `validate_report` |
| `report.py` | effective price, "not confirmed" text, Norwegian "nothing fits" words, labels from `texts` |
| `texts.py` | `EN` and `NO` dictionaries, `set_language`, `get_language` |
| `config.py` | `language` setting |
| `preferences.py` (new) | load and save `preferences.json` |
| `validation.py` | accept Norwegian priority and timeline words |
| `main.py` | `language` command, translated priority and timeline in `list` |

## Update 2: Øre prices and a research time budget

The live run for Update 1 found two problems: a correct price of 7 669,90 was rounded to 7 670 and not found on the page, and one run took about 20 minutes.

### Øre prices (`verify.py`)

`price_on_page(price, text)` tries, for a price with øre:

1. the exact form with øre: "7 669,90", "7669,90", "7 669.90", "7669.90" (all grouping styles from Update 1);
2. the whole-krone forms of the rounded-down and rounded-up price (7 669 and 7 670) in every format from Update 1.

Whole-krone prices keep today's behaviour. Because forms 1 and 2 are checked in the same function, no other file changes.

### Research budget (`tools.py`, `research.py`, `config.py`, `main.py`)

A small `ResearchBudget` object lives in `tools.py` next to `page_log`:

```python
@dataclass
class ResearchBudget:
    max_seconds: float = 360
    max_page_reads: int = 20
    max_searches: int = 25
    started_at: float | None = None      # time.monotonic() at start
    page_reads: int = 0
    searches: int = 0
    cut_short: bool = False
    on_progress: Callable[[str], None] | None = None   # set by main.py

    def start(self) -> None              # reset counters, set started_at
    def allow(self, kind: str) -> bool   # False when a limit is reached; sets cut_short
    def elapsed(self) -> float
```

- `search_web` and `read_page` call `allow()` first. When it returns False they return the message "Limit reached. Stop searching and finish your answer with what you have." They call `on_progress` with a short line before each real search or download.
- `research_item(item, agent, log=None, budget=None)` starts the budget. The system prompt also says: "Use at most about 15 page reads. Finish early when you have enough."
- The time limit is also checked when a tool is called, so a stuck run ends at the next tool call. The agent itself is also given a hard stop with a worker thread and a timeout in `main.py` (`concurrent.futures`, `result(timeout=max_seconds + 60)`). On timeout the chat prints the message and returns. The worker thread is left to finish in the background and its result is ignored.
- If `budget.cut_short` is True, `render_report` adds one line: "Research was cut short because a limit was reached. Results may be incomplete."
- Settings: `RESEARCH_TIME_LIMIT_SECONDS`, `RESEARCH_MAX_PAGE_READS`, `RESEARCH_MAX_SEARCHES` (positive whole numbers; invalid values fall back to the defaults) in `config.Settings` and `.env.example`.
- Progress texts (English and Norwegian) in `texts.py`: "Searching: {query}", "Reading: {host}", "Done in {seconds} seconds."

### Properties for Update 2

*Property 11 (øre prices):* for any price with øre, a page containing the exact form, the rounded-down form or the rounded-up form confirms it, in all formats; a page with only a number that differs by one krone or more from both does not.

*Property 12 (budget limits):* for any limits and any sequence of calls, `allow()` returns True for at most `max_page_reads` page reads and `max_searches` searches, and once it returns False for a kind, `cut_short` is True.

**Validates: Requirements 15.1, 15.2, 15.3, 16.2, 16.3**

## Error Handling

| Problem | What the user sees | Requirement |
|---|---|---|
| Invalid name, link, budget, priority or timeline | A friendly message and the question again | 1.4 to 1.6, 1.11 |
| `wishlist.json` missing | Starts empty, file created on first save | 2.3 |
| `wishlist.json` not valid JSON | Error message, file left untouched | 2.4 |
| Missing `.env` setting | The name of the missing setting, then the program exits | 10.5 |
| Missing AWS credentials or no model access | Message explaining what to check (credentials, region eu-central-1, model access in the Bedrock console) | 8.5 |
| Search returns nothing or fails | The tool returns a short message to the agent, the agent can try another query | 9.3 |
| A page cannot be read | The tool returns a short message, the agent continues | 4.6 |
| Agent result fails `validate_report` | One retry with the problems listed. If it still fails, the report is printed with a warning listing the problems | 4.7, 6 |
| Any error during research | Clear message, back to the chat | 7.5 |
| Unknown command | Short help, continue | 7.4 |
| Store link on a comparison site, or never read | One retry with the problem listed; if still wrong, a warning under the report | 12.2, 12.3 |
| Price not found on the store page | Price shown as unknown with a "could not be confirmed" note, Budget_Fit unknown | 13.5 |
| `preferences.json` missing or broken | Ignored; language from `.env`, then English | 14.2, 14.4 |
| Unsupported language code | List of supported languages, current language kept | 14.10 |

## Testing Strategy

- **Property tests** (`pytest` + `hypothesis`, at least 100 examples each) for the pure logic: validation, storage round trip, budget fit, report validation and rendering.
- **Example tests** for the chat commands (fake typed input and a fake agent), config defaults, `.gitignore` and `.env.example` content, and the tool list having no purchase tool.
- **Edge-case tests** for a missing file, a corrupt file, an empty wishlist, default priority and timeline, and a failing search.
- **Manual run** (not automated) for live behaviour that needs AWS and the internet: whether the agent really finds 3 alternatives in Norway, uses real prices, and avoids inventing data. You run `research 1` on a real product and check the links and prices yourself.

Each property test has a comment in the form `# Feature: shopping-assistant-mvp, Property N: …`.

## Correctness Properties

*A property is a rule that must be true for every valid input. Hypothesis tries many random inputs to look for one that breaks the rule.*

### Property 1: Wishlist round trip

*For any* valid Wishlist_Item data, adding it to a Wishlist_Store and then loading from the JSON file in a new Wishlist_Store returns an item with equal name, link, budget, currency, requirements, priority, timeline, and status `active`, and a non-empty id and creation time.

**Validates: Requirements 1.2, 2.1, 2.2, 2.5, 2.6, 2.7, 11.6**

### Property 2: Ids are unique

*For any* sequence of valid items added to a Wishlist_Store, all stored ids are different.

**Validates: Requirements 1.3**

### Property 3: Input validation accepts only valid values

*For any* text, `validate_link` accepts it only if it is an http or https address with a host; `validate_budget` accepts it only if it is a number greater than zero; `validate_name` accepts it only if it has a non-space character; `validate_priority` and `validate_timeline` accept it only if it is in the allowed list. Everything else raises a `ValueError`.

**Validates: Requirements 1.4, 1.5, 1.6, 1.11**

### Property 4: Wishlist listing shows every item

*For any* non-empty list of Wishlist_Items, the printed list contains each item's number, name, budget, priority and timeline.

**Validates: Requirements 3.1**

### Property 5: Budget fit is correct

*For any* price (a number or unknown) and any budget greater than zero, `budget_fit` returns `unknown` when the price is unknown, `yes` when the price is less than or equal to the budget, and `no` when the price is greater than the budget.

**Validates: Requirements 4.6, 5.2, 5.3, 5.4**

### Property 6: Rendered report shows every required field

*For any* valid ResearchResult, the rendered text contains, for every option, its name, price (or "unknown"), store name, store link, every pro, every con, its budget fit, its price check time when one exists, and its stock and delivery information when present. The original option is marked as the original. Every alternative shows its "why consider" text and its better-value answer. The text ends with the recommendation.

**Validates: Requirements 4.12, 5.1, 5.5, 5.6, 5.7, 5.9, 5.10, 5.11, 6.1**

### Property 7: Report validation matches the rules

*For any* ResearchResult and budget, `validate_report` returns no problems exactly when all of these hold: one original option; at least 3 alternatives or a shortfall note; a valid recommended option; a recommendation of at most 5 sentences; the recommended option fits the budget when any option fits; and, when none fits and prices are known, the recommended option is the cheapest and the recommendation says nothing fits the budget.

**Validates: Requirements 4.4, 4.7, 6.2, 6.3, 6.4, 6.5**

### Property 8: Prices are found in common Norwegian formats

*For any* whole-krone price from 1 to 1 000 000, written in any of the supported formats and placed inside random text without digits, `price_on_page` returns True. *For any* text without digits, it returns False. *For any* two different whole-krone prices, a text containing only the first one does not confirm the second.

**Validates: Requirements 13.4, 13.6**

### Property 9: Store links are checked against the page log

*For any* ResearchResult and PageLog, after `check_options`: every option whose link is on a comparison site, or was never read, has a problem listed; every option whose link (or redirect target) was read has `price_checked_at` equal to that page's `fetched_at`, whatever the AI wrote; and `price_confirmed` is True exactly when the price is written in that page's full text.

**Validates: Requirements 12.2, 12.3, 12.5, 13.3, 13.4, 13.7**

### Property 10: Both languages have every text

*For every* text name in the English dictionary, the Norwegian dictionary has the same name with the same `{placeholders}`, and the other way round. *For any* Priority or Timeline value, its Norwegian word is accepted by validation and stored as the fixed English form.

**Validates: Requirements 14.5, 14.8, 14.9**

## Requirement Coverage Notes

Requirements that are not covered by a property are covered like this:

- **Example tests:** 1.1, 1.8, 2.7, 4.1, 4.8, 5.8, 7.1 to 7.5, 8.4, 8.5, 10.1, 10.3, 10.4, 11.8.
- **Edge-case tests:** 1.7, 1.9, 1.10, 2.3, 2.4, 3.2, 9.3, 10.5.
- **Manual run with real AWS and internet:** 4.2, 4.3, 4.5, 4.9 to 4.13, 8.3.
- **Setup and design checks (by reading the project):** 8.1, 8.2, 8.6, 9.1, 9.2, 10.2, 11.1 to 11.5, 11.7. These are met by the dependency list, the file layout, the comments and the README.
- **Update 1, example tests:** 12.1, 12.4, 13.1, 13.2, 13.5, 14.1 to 14.4, 14.6, 14.7, 14.10.
- **Update 1, manual run:** the AI really choosing store pages (12.1) and answering in the chosen language (14.6) are also checked by hand in both languages.
