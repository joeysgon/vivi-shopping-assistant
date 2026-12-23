# Design Document

## Overview

Receipts are files that belong to one purchase. The design has three parts:

1. **A small file store** (`receipt_store.py`). It checks what a file really is, saves it under a name Vivi makes up, and only ever touches files inside `data/receipts/`.
2. **The purchase record learns about its receipt.** The existing empty `receipt` field becomes a small object with the original file name, type, size and upload time.
3. **Three new routes and some buttons** on the Purchases, Item and Home screens: upload or replace, view or download, and delete.

No AI is involved, and no new Python package is needed. The browser sends the file as the raw request body, so FastAPI does not need its optional form-upload package.

### Decisions (and why)

| Decision | Choice | Why, in simple words |
|---|---|---|
| How the file is sent | `PUT /api/purchases/{id}/receipt` with the file as the request body, the original name in the header `X-Receipt-Filename` (URL-encoded) | Works with plain `fetch(file)`, no extra package, easy to limit the size while reading. |
| How the type is decided | The first bytes of the file ("magic numbers"): `%PDF-`, JPEG `FF D8 FF`, PNG `89 50 4E 47 0D 0A 1A 0A`, WebP `RIFF....WEBP` | A renamed web page or SVG (which can contain scripts) is refused, whatever its name says. |
| File names on disk | `<new uuid>.<pdf\|jpg\|png\|webp>` | The uploaded name never becomes a path, so `../../.env` tricks are impossible. |
| Where the receipt info lives | In `purchases.json`, field `receipt` (it already exists and is `null` everywhere) | No new data file, and old files load unchanged. |
| Order of saving | File first (temp file, then rename), then the purchase record, then the old file is deleted | An interrupted upload can leave an unused file, but never a record that points to a missing or half-written file. |
| Serving the file | Exact type, `X-Content-Type-Options: nosniff`, `Content-Disposition` inline (view) or attachment (download) with the original name, `Cache-Control: no-store`; images also get a strict `Content-Security-Policy` | The browser shows it as a document or picture and never as a page with scripts. |
| Size limit | 10 MB, setting `RECEIPT_MAX_MB` in `.env` | A phone photo or a PDF invoice fits easily. |
| Right after "Mark as purchased" | The Item page goes to `#/purchases?receipt=<purchase id>`, which shows an "Add your receipt?" card for that purchase with "Add receipt" and "Not now" | The user can add it at once or skip it (Req 1.2). |
| Where the helpers live | `receiptBadge()` and `receiptPanel()` in `components.js` | The three screens share one implementation. The existing tests only allow views to import the shared modules. |

## Architecture

```mermaid
flowchart LR
    UI[Purchases / Item / Home screens<br/>components.receiptPanel] -->|PUT file bytes| R[routes_receipts.py]
    UI -->|GET view / download| R
    UI -->|DELETE| R
    R --> RS[receipt_store.py<br/>detect type, save, open, delete]
    R --> PS[purchase_store.py<br/>set_receipt / clear_receipt]
    RS --> F[(data/receipts/*.pdf|jpg|png|webp)]
    PS --> J[(data/purchases.json)]
    DP[routes_purchases.py<br/>delete purchase] --> RS
```

## Files that change

| File | Change |
|---|---|
| `src/shopping_agent/receipt_store.py` | NEW. `detect_type`, `ReceiptStore` (save, path, exists, delete). |
| `src/shopping_agent/purchase_store.py` | `ReceiptInfo` model; `PurchaseRecord.receipt: ReceiptInfo \| None`; `set_receipt`, `clear_receipt`; `public_record(record, receipts)` for answers. |
| `src/shopping_agent/web/routes_receipts.py` | NEW. Upload or replace, view or download, delete. |
| `src/shopping_agent/web/routes_purchases.py` | Answers use `public_record`; deleting a purchase also deletes its receipt file. |
| `src/shopping_agent/web/routes_wishlist.py` | The `purchase` block in item answers uses `public_record`. |
| `src/shopping_agent/web/app.py` | `AppState.receipts`; include `routes_receipts`. |
| `src/shopping_agent/config.py` | `receipt_max_mb` setting (default 10). |
| `src/shopping_agent/texts.py`, `ui_texts.py` | Receipt error messages and labels in both languages. |
| `web/static/api.js` | `apiUpload(path, file)`. |
| `web/static/i18n.js` | `formatSize(bytes)` in the current language. |
| `web/static/components.js` | `receiptBadge(record)`, `receiptPanel(record, onChange)`. |
| `web/static/style.css` | Small styles for the receipt panel and badge, using the theme variables. |
| `web/static/views/purchases.js` | Panel on each record; "Add your receipt?" card for `?receipt=<id>`; delete text mentions the receipt. |
| `web/static/views/item.js` | Panel under the bought-product line; after saving a purchase go to `#/purchases?receipt=<id>`. |
| `web/static/views/home.js` | Badge or "Add receipt" link on each recent purchase. |
| `.gitignore`, `.env.example`, `README.md` | `data/receipts/`; `RECEIPT_MAX_MB`; how receipts work. |

Not touched: research, verification, verdicts, the chat context (it never includes receipts), the terminal app.

## Components and Interfaces

### receipt_store.py

```python
ALLOWED = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}

def detect_type(head: bytes) -> str | None:
    """Return "pdf", "jpg", "png" or "webp" from the first bytes, or None."""
    # pdf:  head.startswith(b"%PDF-")
    # jpg:  head.startswith(b"\xff\xd8\xff")
    # png:  head.startswith(b"\x89PNG\r\n\x1a\n")
    # webp: head[:4] == b"RIFF" and head[8:12] == b"WEBP"

STORED_NAME = re.compile(r"^[0-9a-f]{32}\.(pdf|jpg|png|webp)$")

class ReceiptStore:
    def __init__(self, folder: Path)
    def save(self, data: bytes, kind: str) -> str        # temp file + os.replace; returns the stored name
    def path(self, stored_name: str) -> Path             # ValueError unless STORED_NAME matches and the
                                                         # resolved path is inside the folder
    def exists(self, stored_name: str) -> bool
    def delete(self, stored_name: str) -> None           # missing file is fine
```

### purchase_store.py

```python
class ReceiptInfo(BaseModel):
    stored_name: str          # name in data/receipts/, never shown to the user
    original_name: str        # cleaned: path parts and control characters removed, max 200 characters
    content_type: str         # one of ALLOWED's values
    size: int                 # bytes
    uploaded_at: str          # "YYYY-MM-DD HH:MM"

class PurchaseRecord(BaseModel):
    ...
    receipt: ReceiptInfo | None = None   # was "reserved for later"; old files have null

def clean_filename(raw: str | None, kind: str) -> str
    # takes the last part after / or \, removes control characters, trims, max 200 characters;
    # empty result -> "receipt.<kind>"

class PurchaseStore:
    def set_receipt(self, record_id, info: ReceiptInfo) -> tuple[PurchaseRecord, ReceiptInfo | None]
        # returns the new record and the old info (so the caller can delete the old file)
    def clear_receipt(self, record_id) -> tuple[PurchaseRecord, ReceiptInfo | None]

def public_record(record: PurchaseRecord, receipts: ReceiptStore) -> dict
    # model_dump() with price_display; receipt becomes
    # {original_name, content_type, size, uploaded_at, available} where available = the file exists;
    # stored_name is left out
```

A module-level lock guards the read-change-write of `purchases.json`, because two requests can arrive at the same time.

### routes_receipts.py

| Route | What it does |
|---|---|
| `PUT /api/purchases/{id}/receipt` | Reads the body up to the limit plus one byte. 404 when the purchase is unknown; 413 `receipt_too_large` when bigger than the limit; 422 `receipt_empty` when empty; 415 `receipt_bad_type` when `detect_type` is None. Otherwise saves the file, then `set_receipt`, then deletes the old file. Returns the public record (201 for a new receipt, 200 for a replacement). If `set_receipt` fails, the new file is deleted again. |
| `GET /api/purchases/{id}/receipt` | Sends the file inline. `?download=1` sends it as an attachment. 404 `receipt_not_found` when there is no receipt; 404 `receipt_missing` when the file is gone. |
| `DELETE /api/purchases/{id}/receipt` | Confirmation happens in the browser. `clear_receipt`, then deletes the file. Returns the public record. 404 when there is no receipt. |

Response headers for a file:

```
Content-Type: <exact allowed type>
X-Content-Type-Options: nosniff
Content-Disposition: inline|attachment; filename="<ascii fallback>"; filename*=UTF-8''<percent-encoded original>
Cache-Control: no-store
Cross-Origin-Resource-Policy: same-origin
Content-Security-Policy: default-src 'none'; img-src 'self'; style-src 'unsafe-inline'   (images only)
```

PDFs get no `Content-Security-Policy`, because a strict policy stops the browser's built-in PDF viewer from opening them. They are still safe: they are only served when their first bytes say they are a PDF, the browser is told not to guess another type, and browsers open PDFs in their own locked-down viewer.

Deleting a purchase (`DELETE /api/purchases/{id}`) removes the record first and then its receipt file. Removing a wishlist item does not touch purchases or receipts (as today).

### Front end

`api.js`:

```js
export async function apiUpload(path, file)   // PUT with body = file, headers:
                                              // Content-Type: file.type || "application/octet-stream"
                                              // X-Receipt-Filename: encodeURIComponent(file.name)
                                              // same ApiError handling as the other calls
```

`i18n.js`: `formatSize(bytes)` gives "820 KB" / "1.2 MB" in English and "820 KB" / "1,2 MB" in Norwegian.

`components.js`:

- `receiptBadge(record)`: a green chip "✓ Receipt saved" when `record.receipt` exists and is available, an amber chip "! Receipt file missing" when it is not available, and nothing when there is no receipt.
- `receiptPanel(record, onChange)`:
  - No receipt: a labelled file input (`accept="application/pdf,image/jpeg,image/png,image/webp"`, at least 44px, keyboard usable) shown as an "Add receipt" button, and a line with the allowed types and the size limit.
  - With a receipt: badge, original name, type and size, "View receipt" (a link to the GET route, opened in a new tab with `rel="noopener noreferrer"`), "Download receipt" (the same link with `?download=1` and the `download` attribute), "Replace receipt" (file input) and "Delete receipt" (asks with `confirmDialog`, then DELETE).
  - Missing file: the amber badge, a short message, and "Add receipt again".
  - While uploading: the buttons are disabled and a "Uploading…" status line shows (`role="status"`). Errors appear in the panel with "Try again".
  - After any change it calls `onChange(record)` with the new public record, so the screen can redraw.
  - All text goes through `el()`, so the file name is shown as text only.

Screens:

- **Purchases:** `receiptPanel` on every record card. With `?receipt=<id>`, a card at the top says "Add your receipt?" for that purchase, with the panel and a "Not now" button that removes the query. The delete confirmation says "The receipt is deleted too" when the record has a receipt.
- **Item:** the bought-product card gets the panel for the latest purchase. After saving a purchase, the page goes to `#/purchases?receipt=<new id>` instead of `#/purchases`.
- **Home:** each recent purchase shows `receiptBadge`, or an "Add receipt" link to `#/purchases?receipt=<id>`.

## Data Models

`purchases.json` record, now with a receipt:

```json
{
  "id": "…", "item_id": "…", "product_name": "Bambu Lab P2S Combo", "store_name": "inkClub",
  "price": 7669.9, "currency": "NOK", "purchased_on": "2026-12-20",
  "product_link": "https://…", "option_index": 0, "created_at": "2026-12-20 22:00",
  "receipt": {
    "stored_name": "3f1c…9a.pdf", "original_name": "Ordrebekreftelse 12345.pdf",
    "content_type": "application/pdf", "size": 184322, "uploaded_at": "2026-12-20 22:03"
  }
}
```

Records with `"receipt": null` (all existing ones) load as before. The files live in `data/receipts/`, which is in `.gitignore`.

## Error Handling

| Problem | What the user sees | Requirement |
|---|---|---|
| Wrong type (also a renamed HTML, SVG or text file) | "Only PDF, JPG, PNG or WebP files can be added." No file stored | 1.4, 1.5 |
| Too large or empty | "The file is larger than 10 MB." or "The file is empty." No file stored | 1.6 |
| Upload fails half way | Message and "Try again"; an earlier receipt stays | 1.9, 4.2 |
| Receipt file missing on disk | Amber "Receipt file missing" and "Add receipt again" | 3.6 |
| Unknown purchase | "This purchase was not found." | 1.3 |
| Request from another website | 403, as all other routes | 5.7 |
| `purchases.json` damaged | The existing data-file error; the new file is deleted again | 5.8 |

## Testing Strategy

- **Property tests** (`hypothesis`, at least 100 examples) for type detection, size limits, the upload and download round trip, path safety and replace or delete sequences.
- **Example tests** with `TestClient` and a temporary data folder for each route, the headers, deleting a purchase, removing an item, the missing-file case, a failure while saving the record, and that the chat context has no receipt data.
- **File checks** for the front end: no forbidden DOM functions, view links use `noopener noreferrer`, the file input has a label and the `accept` list, every text key exists in both languages, `.gitignore` lists `data/receipts/`.
- **Node checks**: `formatSize` in both languages, and the render check draws Purchases, Item and Home with no receipt, with a receipt and with a missing file, in both languages and both themes.

Each property test has the comment `# Feature: receipt-vault, Property N: …`.

## Correctness Properties

### Property 1: The type comes from the contents

*For any* bytes and any file name or claimed type sent by the browser, an upload is accepted exactly when the first bytes match PDF, JPEG, PNG or WebP. The stored type and file extension are the detected ones. A file that starts like HTML, SVG, XML, a script or random bytes is refused whatever its name, and nothing is stored.

**Validates: Requirements 1.4, 1.5, 3.4, 3.5**

### Property 2: Size limit

*For any* file length and limit, an upload is accepted exactly when the length is greater than zero and not larger than the limit. A refused upload leaves the receipt folder and `purchases.json` byte-identical.

**Validates: Requirements 1.6**

### Property 3: Upload and download give back the same file

*For any* allowed file content and any original name, uploading and then downloading returns exactly the same bytes, the detected type, and a `Content-Disposition` header whose `filename*` decodes to the cleaned original name. The saved receipt info has the right size and type, and viewing sends the file inline with `nosniff`.

**Validates: Requirements 1.3, 1.7, 3.2, 3.3, 3.4**

### Property 4: Files stay inside the receipt folder

*For any* file name sent by the browser (including `..`, slashes, backslashes, absolute paths, control characters and very long names) and any `stored_name` written into `purchases.json` by hand, Vivi only reads, writes or deletes files inside the receipt folder; the stored name always matches the generated pattern; and the shown name never contains a path separator or a control character.

**Validates: Requirements 5.1, 5.3, 5.4**

### Property 5: One receipt, safely replaced and deleted

*For any* sequence of uploads, failed uploads, replacements and deletions on a purchase, the purchase always has at most one receipt; the receipt folder contains exactly the files of the receipts that exist; a failed upload never changes the earlier receipt; and deleting the receipt keeps the purchase record with all its other fields unchanged.

**Validates: Requirements 1.9, 1.10, 4.2, 4.3**

### Property 6: Old purchases still work

*For any* existing purchase record without a receipt, the store loads it with `receipt` empty, the answers show `receipt: null`, and viewing pages does not rewrite `purchases.json`.

**Validates: Requirements 6.1, 6.2, 6.3**

## Requirement Coverage Notes

- **Example tests:** 1.1, 1.2, 1.8, 2.1 to 2.4, 3.1, 3.6, 4.1, 4.4 to 4.6, 5.2, 5.5 to 5.8, 6.4, 7.1 to 7.5.
- **Render check and manual browser checklist:** the look of the panel in both themes, the file picker on a real device, opening a PDF in the browser's viewer.
- **Documentation and final report:** 8.1 to 8.5.
