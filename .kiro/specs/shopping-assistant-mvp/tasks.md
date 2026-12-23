# Implementation Plan: Shopping Assistant MVP

## Overview

Each task is a small step. We build the safe, simple parts first (data, validation, storage, report logic), then the AI parts, then the terminal chat. Tasks marked with `*` are optional tests. You can skip them for a faster first version, but they help catch mistakes. The language is Python, managed with uv.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster first version.
- Each property test uses `hypothesis` with at least 100 examples and a comment `# Feature: shopping-assistant-mvp, Property N`.
- No paid service is added without asking the user first.

## Tasks

- [x] 1. Set up the project
  - Create the uv project with a `src/shopping_agent` folder and a `tests` folder
  - Add packages: `strands-agents`, `boto3`, `ddgs`, `httpx`, `beautifulsoup4`, `python-dotenv`, `pydantic`; dev packages: `pytest`, `hypothesis`
  - Create `.gitignore` that lists `.env`, `data/wishlist.json`, `.venv` and `__pycache__`
  - Create `.env.example` with the setting names (`BEDROCK_MODEL_ID`, `WISHLIST_PATH`, optional `AWS_PROFILE`) and no real values
  - _Requirements: 8.1, 8.2, 8.6, 9.1, 10.2, 10.3, 10.4_

- [x] 2. Create data shapes, texts and settings
  - [x] 2.1 Write `models.py` with `WishlistItem`, `Option` and `ResearchResult`
    - Include `currency` (default NOK), `status` (default active), priority and timeline lists
    - Add short comments that explain each field
    - _Requirements: 1.8, 1.9, 1.10, 2.6, 2.7, 11.6_
  - [x] 2.2 Write `texts.py` with every message shown to the user
    - Welcome, help, prompts, error messages and the "prices may have changed" note
    - _Requirements: 5.8, 7.1, 7.4, 11.7_
  - [x] 2.3 Write `config.py` with `load_settings()` and `MissingSettingError`
    - Read `.env` with python-dotenv, fix the region to eu-central-1, and use a documented default model id
    - Name the missing setting in the error message
    - _Requirements: 8.3, 8.4, 10.1, 10.5_
  - [x] 2.4 Write example tests for settings
    - Test the model id default, a value from `.env`, and a missing required setting
    - _Requirements: 8.4, 10.1, 10.5_

- [x] 3. Add input validation
  - [x] 3.1 Write `validation.py` with `validate_name`, `validate_link`, `validate_budget`, `validate_priority`, `validate_timeline`
    - Raise `ValueError` with a friendly message on bad input
    - _Requirements: 1.4, 1.5, 1.6, 1.7, 1.11_
  - [x] 3.2 Write property test for input validation
    - **Property 3: Input validation accepts only valid values**
    - **Validates: Requirements 1.4, 1.5, 1.6, 1.11**

- [x] 4. Build the wishlist storage
  - [x] 4.1 Write `wishlist_store.py` with `WishlistStore` (`load`, `add`, `get`)
    - Create a uuid4 id and status `active` when adding
    - Write to a temporary file, then replace the real file
    - Missing file gives an empty list; invalid JSON raises `WishlistFileError` and leaves the file unchanged
    - _Requirements: 1.2, 1.3, 2.1, 2.2, 2.3, 2.4, 2.6, 2.7, 11.3_
  - [x] 4.2 Write property test for the wishlist round trip
    - **Property 1: Wishlist round trip**
    - **Validates: Requirements 1.2, 2.1, 2.2, 2.5, 2.6, 2.7, 11.6**
  - [x] 4.3 Write property test for unique ids
    - **Property 2: Ids are unique**
    - **Validates: Requirements 1.3**
  - [x] 4.4 Write edge-case tests for storage
    - Test a missing file, an invalid JSON file that stays unchanged, and empty requirements
    - _Requirements: 1.7, 2.3, 2.4_

- [x] 5. Checkpoint: models, validation and storage
  - Run `uv run pytest` and make sure everything passes. Ask the user if questions come up.

- [x] 6. Build the report logic
  - [x] 6.1 Write `budget_fit(price, budget)` in `report.py`
    - Return yes, no or unknown
    - _Requirements: 4.6, 5.2, 5.3, 5.4_
  - [x] 6.2 Write property test for budget fit
    - **Property 5: Budget fit is correct**
    - **Validates: Requirements 4.6, 5.2, 5.3, 5.4**
  - [x] 6.3 Write `validate_report(result, budget)` in `report.py`
    - Check the seven rules from the design and return a list of problems
    - _Requirements: 4.4, 4.7, 6.2, 6.3, 6.4, 6.5_
  - [x] 6.4 Write property test for report validation
    - **Property 7: Report validation matches the rules**
    - **Validates: Requirements 4.4, 4.7, 6.2, 6.3, 6.4, 6.5**
  - [x] 6.5 Write `render_report(result, item)` in `report.py`
    - Print every option in the same layout, mark the original, show price check time, stock and delivery, add the "prices may have changed" note, and end with the recommendation
    - _Requirements: 4.12, 5.1, 5.5, 5.6, 5.7, 5.8, 5.9, 5.10, 5.11, 6.1_
  - [x] 6.6 Write property test for the rendered report
    - **Property 6: Rendered report shows every required field**
    - **Validates: Requirements 4.12, 5.1, 5.5, 5.6, 5.7, 5.9, 5.10, 5.11, 6.1**

- [x] 7. Build the web tools
  - [x] 7.1 Write `tools.py` with `search_web` and `read_page`
    - Use `ddgs` for search and `httpx` + `beautifulsoup4` to read a page as text
    - Return a short message on errors or empty results instead of raising
    - Do not add any tool that can buy or send anything
    - _Requirements: 4.2, 4.3, 9.1, 9.2, 9.3, 11.4, 11.8_
  - [x] 7.2 Write edge-case tests for the tools
    - Use a fake failing search and a fake failing page download, and check that a message is returned
    - _Requirements: 9.3, 11.8_

- [x] 8. Build the research agent
  - [x] 8.1 Write `build_agent()` in `research.py`
    - Strands `Agent` with `BedrockModel` (region eu-central-1), the tools list, and a system prompt with the rules from the design
    - Confirm the structured-output call against the installed Strands version
    - _Requirements: 4.1, 4.9, 4.10, 4.11, 4.12, 4.13, 8.2, 8.3, 11.4_
  - [x] 8.2 Write `research_item()` in `research.py`
    - Build the prompt from the item's name, link, budget and requirements
    - Validate the result, retry once with the problems listed, and raise `ResearchError` on failure
    - Turn Bedrock credential or access errors into a helpful message
    - _Requirements: 4.1, 4.4, 4.7, 8.5_
  - [x] 8.3 Write example tests with a fake agent
    - Check that the prompt contains the item fields, that one retry happens after a failed validation, and that a Bedrock access error gives the help message
    - _Requirements: 4.1, 8.5_

- [x] 9. Build the terminal chat
  - [x] 9.1 Write `main.py` with the chat loop and the `add`, `list`, `help` and `quit` commands
    - Ask for name, link, budget, requirements, optional priority and timeline, and ask again on invalid input
    - Print the welcome message, the list with number, name, budget, priority and timeline, and a message for an empty list
    - Show help on unknown commands
    - _Requirements: 1.1, 1.4, 1.5, 1.6, 1.8, 3.1, 3.2, 7.1, 7.2, 7.3, 7.4_
  - [x] 9.2 Write property test for the wishlist listing
    - **Property 4: Wishlist listing shows every item**
    - **Validates: Requirements 3.1**
  - [x] 9.3 Add the `research <number>` command to `main.py`
    - Show "Researching..." while the agent works, print the report, and catch all errors so the chat keeps running
    - _Requirements: 4.8, 7.2, 7.5_
  - [x] 9.4 Write example tests for the chat
    - Use fake typed input and a fake agent to test the add flow, quit, unknown command and an agent failure
    - _Requirements: 1.1, 1.8, 7.1, 7.3, 7.4, 7.5_

- [x] 10. Write the README
  - Explain setup with uv, how to enable Claude model access in Bedrock (eu-central-1), how to set up AWS credentials, how to copy `.env.example` to `.env`, how to run, and what is planned for later versions
  - _Requirements: 8.5, 10.4, 11.5_

- [x] 11. Final checkpoint: run everything
  - Run `uv run pytest`, then run the app yourself and try `add`, `list` and `research 1` on a real product
  - Check the links and prices in the report by hand, since this part cannot be tested automatically
  - _Requirements: 4.2, 4.3, 4.5, 4.9, 4.10, 4.11, 4.13, 8.3_

- [x] 12. Use real store pages and prices the program confirms (Update 1)
  - [x] 12.1 Add the page log to `tools.py`
    - Add `PageRecord`, `PageLog` (`clear`, `record`, `find` matching url or final url) and a shared `page_log`
    - Make `_download` return the HTML and the final address after redirects
    - In `read_page`, record the FULL page text and the local download time, then give the agent the shortened text as today
    - Keep the existing tests passing (update fakes of `_download` for the new return value)
    - _Requirements: 13.1, 13.7, 12.5_
  - [x] 12.2 Write `verify.py` with `COMPARISON_SITES`, `normalize_url`, `is_comparison_site`, `price_on_page` and `check_options`
    - Add `price_confirmed: bool | None = None` to `Option` in `models.py`
    - `check_options` always overwrites `price_checked_at` from the page log and sets `price_confirmed`
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 13.3, 13.4, 13.6, 13.7_
  - [x] 12.3 Write property test for price formats
    - **Property 8: Prices are found in common Norwegian formats**
    - **Validates: Requirements 13.4, 13.6**
  - [x] 12.4 Write property test for store link checks
    - **Property 9: Store links are checked against the page log**
    - **Validates: Requirements 12.2, 12.3, 12.5, 13.3, 13.4, 13.7**
  - [x] 12.5 Connect the checks to research and the report
    - In `research.py`: clear `page_log` at the start, run `check_options` before `validate_report` (both on the first try and the retry), and add the store-page rules to the system prompt
    - In `report.py`: use the effective price (None when not confirmed) for budget fit and validation, and show "unknown (could not be confirmed on the store page)"
    - _Requirements: 4.9, 12.1, 12.2, 12.3, 13.2, 13.3, 13.5_
  - [x] 12.6 Write example tests for the research flow with page checks
    - Fake agent and fake page log: a comparison-site link causes one retry; an unread link causes one retry; an AI-written check time is replaced; an unconfirmed price shows as unknown with budget fit unknown
    - _Requirements: 12.2, 12.3, 13.2, 13.3, 13.5_

- [x] 13. Add English and Norwegian (Update 1)
  - [x] 13.1 Turn `texts.py` into two dictionaries `EN` and `NO`
    - Keep every existing name working (`texts.WELCOME`, `texts.item_added(...)`) through a module-level `__getattr__`
    - Add `LANGUAGES`, `set_language`, `get_language`, the language command texts, the "not confirmed" price text, yes/no/unknown labels and the Norwegian priority and timeline words
    - Keep all existing tests passing in English
    - _Requirements: 11.7, 14.1, 14.5, 14.9_
  - [x] 13.2 Write property test for both languages
    - **Property 10: Both languages have every text**
    - **Validates: Requirements 14.5, 14.8, 14.9**
  - [x] 13.3 Add the language setting, saved choice and `language` command
    - `config.py`: `LANGUAGE` setting (`en` or `no`, default `en`); `.env.example` updated
    - New `preferences.py`: load and save `preferences.json` next to the wishlist file; ignore a missing or broken file
    - `main.py`: `language en` / `language no` command, confirmation in the new language, list of languages for a bad code; start-up applies saved choice, then `.env`
    - `validation.py`: accept Norwegian priority and timeline words, return the fixed English form; `list` shows them in the current language
    - _Requirements: 14.2, 14.3, 14.4, 14.7, 14.8, 14.10_
  - [x] 13.4 Make the agent answer in the current language
    - `build_prompt` adds the language line for the current language
    - `report.py`: labels from `texts`, and `says_nothing_fits` also accepts the Norwegian words
    - _Requirements: 6.5, 14.5, 14.6_
  - [x] 13.5 Write example tests for languages
    - Language command switches and saves; saved choice is used on the next start; bad code keeps the language; Norwegian priority words are stored in English; the prompt contains the Norwegian line; a Norwegian report uses "ja / nei / ukjent"
    - _Requirements: 14.2, 14.3, 14.4, 14.6, 14.8, 14.10_

- [x] 14. Update the README and run the final check for Update 1
  - README: the `language` command, `LANGUAGE` in `.env`, why some prices show as "could not be confirmed", and that links now go to stores
  - Run `uv run pytest`, then run the app, research one item in English and once in Norwegian, and check the store links and prices by hand
  - _Requirements: 11.5, 12.1, 13.5, 14.3, 14.6_

- [x] 15. Confirm prices with øre (Update 2)
  - [x] 15.1 Extend `price_on_page` in `verify.py` for prices with øre
    - Accept the exact form with øre ("7 669,90", "7669.90") and the rounded-down and rounded-up whole-krone forms in every existing format
    - Keep the rule that a number inside a longer number is not a match
    - _Requirements: 15.1, 15.2, 15.3_
  - [x] 15.2 Write property test for øre prices
    - **Property 11: Øre prices are confirmed**
    - **Validates: Requirements 15.1, 15.2, 15.3**

- [x] 16. Limit and show research progress (Update 2)
  - [x] 16.1 Add `ResearchBudget` to `tools.py` and use it in `search_web` and `read_page`
    - Count searches and page reads, check the time, return the "limit reached" message, call `on_progress`, keep the 15 second download timeout
    - _Requirements: 16.1, 16.2, 16.3, 16.5, 16.7_
  - [x] 16.2 Write property test for the budget limits
    - **Property 12: Budget limits hold**
    - **Validates: Requirements 16.2, 16.3**
  - [x] 16.3 Add the settings, progress texts and cut-short note
    - `config.py` and `.env.example`: the three `RESEARCH_*` settings with defaults
    - `texts.py`: progress lines and the cut-short note in English and Norwegian
    - `report.py`: print the cut-short note when the budget says so
    - _Requirements: 16.3, 16.5, 16.6_
  - [x] 16.4 Connect the budget to research and the chat
    - `research_item` starts the budget and the system prompt asks for at most about 15 page reads
    - `main.py`: print progress lines, run research in a worker thread with a hard timeout, print the elapsed time, and return to the chat on timeout
    - _Requirements: 16.1, 16.4, 16.5, 16.8_
  - [x] 16.5 Write example tests for the budget flow
    - Fake agent that keeps calling tools: stops at the limits, report shows the cut-short note, a hanging fake agent ends with the timeout message, progress lines and elapsed time are printed in both languages
    - _Requirements: 16.1, 16.3, 16.4, 16.5, 16.8_

- [x] 17. Final check for Update 2
  - Update the README (new settings, øre prices, time limit), run `uv run pytest`, then run one live research and note how long it took
  - _Requirements: 15.1, 16.1, 16.8_

## Task Dependency Graph

```json
{
"waves": [
  { "id": 0, "tasks": ["1"] },
  { "id": 1, "tasks": ["2.1", "2.2", "2.3", "3.1", "7.1"] },
  { "id": 2, "tasks": ["2.4", "3.2", "4.1", "6.1", "7.2"] },
  { "id": 3, "tasks": ["4.2", "4.3", "4.4", "6.2", "6.3"] },
  { "id": 4, "tasks": ["5", "6.4", "6.5", "8.1"] },
  { "id": 5, "tasks": ["6.6", "8.2"] },
  { "id": 6, "tasks": ["8.3", "9.1"] },
  { "id": 7, "tasks": ["9.2", "9.3"] },
  { "id": 8, "tasks": ["9.4", "10"] },
  { "id": 9, "tasks": ["11"] },
  { "id": 10, "tasks": ["12.1", "13.1"] },
  { "id": 11, "tasks": ["12.2", "13.2"] },
  { "id": 12, "tasks": ["12.3", "12.4", "13.3"] },
  { "id": 13, "tasks": ["12.5"] },
  { "id": 14, "tasks": ["12.6", "13.4"] },
  { "id": 15, "tasks": ["13.5"] },
  { "id": 16, "tasks": ["14"] },
  { "id": 17, "tasks": ["15.1", "16.1"] },
  { "id": 18, "tasks": ["15.2", "16.2", "16.3"] },
  { "id": 19, "tasks": ["16.4"] },
  { "id": 20, "tasks": ["16.5"] },
  { "id": 21, "tasks": ["17"] }
]
}
```
