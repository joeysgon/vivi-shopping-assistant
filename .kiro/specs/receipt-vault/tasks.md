# Implementation Plan: Receipt Vault

## Overview

First the file store and the purchase record, then the routes, then the buttons on the three screens, then the checks. Each task reports what it changed in each file. Research, verification, verdicts, the chat and the terminal app are not changed. The language is Python for the back end and plain JavaScript for the front end.

## Notes

- Tasks marked with `*` are optional tests.
- Tests use temporary data folders only, never the real `data/` folder, and never call Bedrock or the internet.
- Property tests use `hypothesis` with at least 100 examples and the comment `# Feature: receipt-vault, Property N`.
- New text keys go into `ui_texts.py` and `texts.py` in both languages, in a delimited block `# --- receipts ---`.
- The front end is checked with file checks, the Node syntax check and the Node render check. The README gets a short checklist for your own browser.

## Tasks

- [x] 1. File store and purchase record
  - [x] 1.1 Write `receipt_store.py`
    - `ALLOWED`, `detect_type(head)`, `STORED_NAME` pattern, `ReceiptStore(folder)` with `save`, `path`, `exists`, `delete`; save writes a temp file and renames it; `path` refuses any name that does not match the pattern or resolves outside the folder
    - Add `data/receipts/` to `.gitignore`
    - _Requirements: 1.4, 5.1, 5.3, 5.4, 5.5, 5.8_
  - [x] 1.2 Write property test for type detection
    - **Property 1: The type comes from the contents** (store level: `detect_type` over random bytes, real signatures, and HTML, SVG, XML and script starts)
    - **Validates: Requirements 1.4, 1.5**
  - [x] 1.3 Add the receipt to the purchase record
    - `purchase_store.py`: `ReceiptInfo`, `PurchaseRecord.receipt: ReceiptInfo | None`, `clean_filename`, `set_receipt`, `clear_receipt`, `public_record(record, receipts)` (no `stored_name`, adds `available`), and a lock around read-change-write
    - `config.py`: `receipt_max_mb` from `RECEIPT_MAX_MB` (default 10; invalid values use the default); `.env.example` line
    - _Requirements: 1.7, 1.10, 4.3, 5.3, 6.1_

- [x] 2. Receipt routes
  - [x] 2.1 Write `web/routes_receipts.py` and connect it
    - `PUT`, `GET` (inline, or attachment with `?download=1`) and `DELETE /api/purchases/{id}/receipt`, with the size limit while reading, the errors and headers from the design, and the save order: file, record, then old file
    - `app.py`: `AppState.receipts` and include the router; `routes_purchases.py` and `routes_wishlist.py` answers use `public_record`; deleting a purchase deletes its receipt file
    - `texts.py`: error messages in both languages
    - _Requirements: 1.3, 1.5, 1.6, 1.9, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 4.2, 4.3, 4.5, 4.6, 5.2, 5.7, 5.8, 6.2_
  - [x] 2.2 Write property test for the size limit
    - **Property 2: Size limit**
    - **Validates: Requirements 1.6**
  - [x] 2.3 Write property test for the round trip
    - **Property 3: Upload and download give back the same file**
    - **Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**
  - [x] 2.4 Write property test for path safety
    - **Property 4: Files stay inside the receipt folder**
    - **Validates: Requirements 5.1, 5.3, 5.4**
  - [x] 2.5 Write property test for replace and delete sequences
    - **Property 5: One receipt, safely replaced and deleted**
    - **Validates: Requirements 1.9, 1.10, 4.2, 4.3**
  - [x] 2.6 Write property test and example tests for old data and the other routes
    - **Property 6: Old purchases still work**
    - Example tests: renamed HTML and SVG files refused through the API; foreign `Origin` gets 403; deleting a purchase deletes the file; removing a wishlist item keeps the purchase and receipt; missing file gives `receipt_missing` and `available: false`; a failure while saving the record deletes the new file; the chat context contains no receipt data
    - **Validates: Requirements 3.6, 4.5, 4.6, 5.2, 5.7, 5.8, 6.1, 6.2, 6.3**

- [x] 3. Checkpoint: back end
  - Run `uv run pytest` and make sure everything passes, old and new. Ask the user if questions come up.

- [x] 4. Receipt buttons on the screens
  - [x] 4.1 Add the shared front end helpers
    - `api.js`: `apiUpload(path, file)`; `i18n.js`: `formatSize(bytes)`; `components.js`: `receiptBadge(record)` and `receiptPanel(record, onChange)` as in the design; `style.css`: panel and badge styles with theme variables only
    - `ui_texts.py`: receipt labels in both languages
    - _Requirements: 1.1, 1.8, 1.9, 2.1, 2.2, 3.1, 3.2, 4.1, 4.4, 5.6, 7.1, 7.2, 7.3, 7.4, 7.5_
  - [x] 4.2 Use the helpers on the Purchases, Item and Home screens
    - `views/purchases.js`: panel on every record; "Add your receipt?" card for `?receipt=<id>` with "Not now"; delete confirmation mentions the receipt
    - `views/item.js`: panel under the bought-product line; after saving a purchase go to `#/purchases?receipt=<new id>`
    - `views/home.js`: badge or "Add receipt" link on each recent purchase
    - Update the comment at the top of `purchases.js` (it said nothing is uploaded)
    - _Requirements: 1.1, 1.2, 2.1, 2.3, 2.4, 4.5_
  - [x] 4.3 Write file checks and Node checks for the front end
    - No forbidden DOM functions; view and download links have `noopener noreferrer`; the file input has a label, the `accept` list and 44px height; `confirmDialog` before delete; `apiUpload` sends the file name only in the header; every text key exists in both languages; `formatSize` examples in both languages with Node (skipped without Node)
    - _Requirements: 3.1, 4.4, 5.6, 7.1, 7.3, 7.4_

- [-] 5. Final checks, README and the local link
  - Extend the Node render check: Purchases, Item and Home with no receipt, with a receipt and with a missing file, plus the `?receipt=` card, in both languages and both themes; upload a small real PNG and PDF through the API on the temp server
  - README: how to add, view, download, replace and delete a receipt, allowed types, the size limit and where the files are stored, plus a short browser checklist
  - Run `uv run pytest`; restart the dashboard on `http://127.0.0.1:8000` with your real data (viewing does not change it); report the link, the results and every changed file
  - Commit and push to `joeysgon/vivi-shopping-assistant` after a secret scan that confirms `data/receipts/` and other private files are not included
  - _Requirements: 5.5, 6.3, 6.4, 8.1, 8.2, 8.3, 8.4, 8.5_

## Task Dependency Graph

```json
{
"waves": [
  { "id": 0, "tasks": ["1.1"] },
  { "id": 1, "tasks": ["1.2", "1.3"] },
  { "id": 2, "tasks": ["2.1"] },
  { "id": 3, "tasks": ["2.2", "2.3", "2.4", "2.5", "2.6", "4.1"] },
  { "id": 4, "tasks": ["3", "4.2"] },
  { "id": 5, "tasks": ["4.3"] },
  { "id": 6, "tasks": ["5"] }
]
}
```
