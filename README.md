# Vivi, your shopping assistant (MVP)

Vivi ("Your shopping assistant") is a small terminal app and local web dashboard that helps you decide what to buy. You keep a wishlist, then ask an AI agent to research one item. The agent searches the web, compares options, and prints a report with prices, stock, delivery and a recommendation. The AI is Claude on Amazon Bedrock (region `eu-central-1`).

It only gives advice. It never buys anything.

## How it was built

Vivi was built step by step with Kiro spec-driven development: requirements, then design, then tasks, for every change.

- [How Vivi was built](docs/how-it-was-built.md): the steps, the fixes after each live test, and the design rules.
- [UI/UX plan](docs/ui-ux-plan.md): the dashboard design written before it was built.
- [The three specs](.kiro/specs): `shopping-assistant-mvp`, `shopping-dashboard-ui`, `vivi-ui-update` and `receipt-vault`, each with requirements, design and tasks.

## Quick start with desktop icons (Windows)

After the first setup you do not need to type commands. Two icons on the Windows desktop do it for you:

| Icon | What it does |
|---|---|
| **Vivi** | Starts Vivi and opens http://127.0.0.1:8000 in your browser. The window also tells you if your AWS login is still active. Keep the window open while you use Vivi; close it to stop Vivi. |
| **Vivi - AWS login** | Runs `aws login`. Needed only for **Research** and the **Assistant chat**, when the window says the session expired. No restart of Vivi is needed. |

To create or recreate the icons, run this once in Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File "\\wsl.localhost\Ubuntu-24.04\home\joeysg\shopping-agent\scripts\install-desktop-icons.ps1"
```

The icons run `scripts/start-vivi.sh` and `scripts/aws-login.sh`. The icon picture is drawn from the Vivi logo by `scripts/make_icon.py`.

## 1. Set up the project

You need [uv](https://docs.astral.sh/uv/) (it installs Python 3.12+ for you if needed).

```bash
cd ~/shopping-agent
uv sync
```

## 2. Log in to AWS

The app calls Amazon Bedrock, so it needs AWS credentials. Use one of these:

```bash
# Option A: browser login (AWS CLI v2, recent version)
aws login

# Option B: configure a profile (SSO or access keys)
aws configure
```

Check that it works:

```bash
aws sts get-caller-identity
```

If you use a named profile, put its name in `.env` as `AWS_PROFILE=your-profile` (see step 4).

**Never put AWS keys in the code, in `.env.example`, or in git.** The app never reads keys itself. The AWS library finds your login on its own.

## 3. Enable Claude in Bedrock (eu-central-1)

1. Open the [Bedrock console](https://console.aws.amazon.com/bedrock/) and switch the region to **Europe (Frankfurt) eu-central-1**.
2. Make sure access to the Anthropic Claude model is enabled for your account. Some accounts must submit the Anthropic use-case form first, and it can take a little while to be verified.
3. The default model id is `eu.anthropic.claude-sonnet-4-6`. This is an **inference profile id** and it starts with `eu.`. Do not remove the `eu.` part.

Test model access from the terminal:

```bash
aws bedrock-runtime converse \
  --region eu-central-1 \
  --model-id eu.anthropic.claude-sonnet-4-6 \
  --messages '[{"role":"user","content":[{"text":"Say hello"}]}]'
```

If you get a short answer back, you are ready. To use another model, set `BEDROCK_MODEL_ID` in `.env`.

## 4. Create your `.env` file

```bash
cp .env.example .env
```

All settings are optional:

| Setting | Meaning | Default |
|---|---|---|
| `BEDROCK_MODEL_ID` | Claude model id on Bedrock | `eu.anthropic.claude-sonnet-4-6` |
| `WISHLIST_PATH` | Where the wishlist file is saved | `data/wishlist.json` |
| `AWS_PROFILE` | Named AWS profile to use (remove the `#` to set it) | not set |
| `LANGUAGE` | `en` (English) or `no` (Norwegian) | `en` |
| `RESEARCH_TIME_LIMIT_SECONDS` | Most seconds one research run may take | `360` |
| `RESEARCH_MAX_PAGE_READS` | Most store pages read in one run | `20` |
| `RESEARCH_MAX_SEARCHES` | Most web searches in one run | `25` |
| `DASHBOARD_PORT` | Port of the web dashboard | `8000` |
| `RECEIPT_MAX_MB` | Biggest receipt file in MB (whole number above 0) | `10` |

The three `RESEARCH_` settings keep a run short and cheap. Use whole numbers above 0. An empty or invalid value uses the default.

The region is fixed to `eu-central-1` in the code. `.env` is ignored by git.

## 5. Run it

```bash
uv run python -m shopping_agent
```

Shorter alternative (same thing):

```bash
uv run shopping-agent
```

## Run the web dashboard

The dashboard is a web page that runs on your own computer. The terminal app above still works as before.

```bash
uv run python -m shopping_agent.web
```

Shorter alternative (same thing):

```bash
uv run shopping-agent-web
```

Then open <http://127.0.0.1:8000> in your browser. Stop it with `Ctrl+C`.

- To use another port, add `DASHBOARD_PORT=8001` to `.env`.
- It only accepts connections from your own computer (`127.0.0.1`). Other devices on your network cannot reach it.
- Research and the Assistant need AWS. If your session has expired, run `aws login` first.

### What each screen does

| Screen | What it does |
|---|---|
| **Home** | Three lists: **Worth a look now** (items whose price looks good), **Planning** (items you still want) and **Purchased** (what you bought, with a total). The round **+** button adds an item. |
| **Add item** | Three steps: what and where (name, link), how much (budget, requirements), when (priority, timeline). Mistakes are shown next to the field and your answers are kept. After saving you can start research. |
| **Wishlist** | All your items with their verdict. You can sort by priority or by date added. |
| **Item page** | The verdict, the saved prices, **Option cards** (an action row on top of each, tap one for details, and the store button opens the store page in a new tab), your requirements and the recommendation last. You can press **Research** (progress lines show while it works). See "Product cards and the action row" below. |
| **Purchases** | Everything you bought, with totals per year, search and a store filter. You can correct or delete a purchase. Marking an item as purchased asks for store, price and date. Each purchase can keep a receipt (see "Receipts" below). |
| **Watch** | Shows your items and the date of their last report. Automatic price monitoring is planned for a later version. |
| **Assistant** | A chat that answers only from your saved wishlist, reports and purchases. It never buys anything. It starts new research only after you press the **Research now** button it offers. |

### Product cards and the action row

Every product card on the Item page (your own product and every alternative) has a row of four actions at the top:

**Mark as purchased | Ask the assistant about this | Edit | Remove**

- **Mark as purchased** on an alternative stores that exact product: its name, store, price and store link. You see it on Wishlist, the Item page, Purchases and Home. Once an item is purchased this action is not shown.
- **Ask the assistant about this** opens the Assistant with the product name in the message box. It is only filled in, never sent.
- **Edit** opens the edit form of the item.
- **Remove** on an alternative only hides it (after you confirm). A note on the page says how many are hidden, and **Show hidden options** brings them back. Hidden options are ignored in the verdict. **Remove** on your own product deletes the whole item.

Every card also keeps **Open in store** and the details button.

### Receipts

You can keep one receipt for each purchase.

- **Add:** right after **Mark as purchased**, Vivi asks "Add your receipt?". Press **Add receipt** and choose the file, or press **Not now**. You can also add it later: on the **Purchases** screen or on the **Item page** of a bought item, press **Add receipt**. On Home, the link **Add receipt** on a purchase takes you to the right place.
- **View:** press **View receipt**. The file opens in a new tab.
- **Download:** press **Download receipt**.
- **Replace:** press **Replace receipt** and choose another file. The old file is removed.
- **Delete:** press **Delete receipt** and confirm. The purchase stays in your list. Deleting a purchase also deletes its receipt.

Allowed types: **PDF, JPG, PNG and WebP**. HEIC photos (the iPhone default) are not accepted: take a screenshot of the receipt or save the photo as JPG first. Vivi checks what the file really is, not only its name.

The size limit is **10 MB**. To change it, set `RECEIPT_MAX_MB` in `.env`.

The files stay in `data/receipts/` on your computer. They are never sent to the AI and are never pushed to GitHub (`data/` is ignored by git). If a file disappears from that folder, the purchase shows "Receipt file missing" and you can add it again.

Browser checklist for receipts:

1. Mark an item as purchased and add a **PDF** receipt. Then add a **photo** (JPG or PNG) to another purchase.
2. Press **View receipt** (new tab) and **Download receipt**.
3. **Replace** a receipt, then **Delete** one.
4. Delete a purchase that has a receipt. The confirmation should say the receipt is deleted too.
5. Try a wrong file type (for example a `.txt` file). You should see a clear message and nothing is saved.
6. Check Purchases, an Item page and Home in English and Norwegian, in light and dark.

### Theme (light and dark)

The round button in the header switches between light and dark. Until you choose, Vivi follows your system setting. After you choose, the browser remembers it (in this browser only).

### Language

Use the **EN / NO** buttons. They sit under the Assistant tab in the navigation (in the second row of the bottom bar on a phone). The choice is saved in `data/preferences.json` and is shared with the terminal app. A report keeps the language it was researched in. The Item page tells you when it is in the other language, and you can research again.

### New data files

Besides `data/wishlist.json` and `data/preferences.json`, the dashboard writes `data/reports.json` (the latest saved report per item) and `data/purchases.json` (your purchases). They sit next to the wishlist file and are ignored by git. If you delete a file, only that data is lost.

### The verdict in plain words

The verdict compares the **lowest confirmed price** with your budget:

| Verdict | When |
|---|---|
| **Good moment** | at least 15 % below your budget |
| **At budget** | up to your budget |
| **Close** | up to 10 % above your budget |
| **Wait** | more than 10 % above your budget |

Only prices that were confirmed on the store page count. With no confirmed price the verdict says so instead of guessing. It is advice, not a promise: prices can change after the check.

### How prices are confirmed

The program opens the store page and checks that the price is written there. Only then is it shown as confirmed. Otherwise the card says the price could not be confirmed and it is left out of the verdict. Reports older than 3 days are marked as old.

## Commands (terminal app)

| Command | What it does |
|---|---|
| `add` | Add a product (asks for name, link, budget in NOK, requirements, priority, timeline) |
| `list` | Show your wishlist with numbers |
| `research <number>` | Research the item with that number, for example `research 1` |
| `language en` or `language no` | Switch between English and Norwegian |
| `help` | Show the commands |
| `quit` | Leave the assistant |

Priority is Low, Medium or High (Enter = Medium). Timeline is ASAP, within 3 months, within 6 months or no rush (Enter = no rush).

## Language (English or Norwegian)

Type `language en` or `language no` in the app. Menus, reports and the AI's answers then use that language. Your choice is saved in `data/preferences.json` and used next time. You can also set `LANGUAGE=en` or `LANGUAGE=no` in `.env`. If both exist, the saved choice wins over `.env`.

## Store links and prices

- Links in the report go to the store's own product page. Comparison sites such as Prisjakt are only used to find which stores sell the product.
- The program checks that each price is written on the store page. If it is not, the report shows "could not be confirmed on the store page" and the budget fit is unknown. Some shops load prices with JavaScript, so the program cannot see them. Showing "unknown" is honest and safer than a wrong price.
- Prices with øre (for example 7 669,90) are confirmed too. The page may show the exact price or the price rounded down or up to whole kroner (7 669 or 7 670).
- The "price checked" time is recorded by the program when it opened the page. The AI does not choose it.

## While it researches

The app prints a short line for each step, such as `Searching: ...` and `Reading: shop.example.com`. When the report is done it prints `Done in N seconds.`

If a limit from the table above is reached, the research stops and the report says: "Research was cut short because a limit was reached. Results may be incomplete." You can raise the limits in `.env` and run `research` again.

## Example session

```text
Welcome to Vivi, your shopping assistant!
> add
Product name: Noise-cancelling headphones
Product link (http or https): https://www.example.com/headphones
Budget in NOK: 3000
Requirements (press Enter to skip): over-ear, 30h battery
Priority - Low, Medium or High (press Enter for Medium): High
Timeline - ASAP, within 3 months, within 6 months or no rush (press Enter for no rush): within 3 months
Added 'Noise-cancelling headphones' to your wishlist as number 1.
> list
1. Noise-cancelling headphones | budget: 3000 NOK | priority: High | timeline: within 3 months
> research 1
Researching... this can take a minute.
(report with options, prices, stock, delivery and a recommendation)
> quit
Goodbye!
```

## Run the tests

```bash
uv run pytest
```

The tests do not call AWS or the internet.

There is also an optional check that draws every dashboard screen in a fake browser (jsdom). It is skipped by default. To run it, install jsdom once, then switch it on:

```bash
mkdir -p /tmp/shop_jsdom && (cd /tmp/shop_jsdom && npm install jsdom)
RUN_RENDER_CHECK=1 uv run pytest tests/test_frontend_render.py
```

`npm` and `node` come with the dev dependency `nodejs-wheel-binaries` (installed by `uv sync`). The script `tests/frontend/run_render_check.sh` starts a temporary dashboard on port 8767 with a temporary data folder and never touches `data/`.

## Manual checklist for your own browser

The automatic tests cannot click through a real browser, so try this once. Start the dashboard first.

1. **Phone width:** open the browser developer tools (F12), switch on the device toolbar and set the width to 390 px. Every screen should be readable without sideways scrolling.
2. **Keyboard only:** press `Tab` through the navigation and the forms. A focus outline should always be visible. `Enter` confirms and `Esc` closes dialogs.
3. **Add an item in 3 steps.** Try once with a wrong link (for example `abc`) and check that the message appears next to the field and your answers stay.
4. **Research it** from the Item page in English, then switch to Norwegian and research again. Progress lines should show on the Item page and a banner on the other screens.
5. **Store links:** a store button should open the store page in a new tab.
6. **Mark as purchased.** The item should show on Home (Purchased) and on Purchases.
7. **Delete the purchase.** The item should be back in Planning.
8. **Assistant:** ask a question. Press **Research now** only when it is offered.
9. **Language:** switch EN/NO on every screen.
10. **Reload** the page (F5). You should stay on the same screen.
11. **Stop the server** (`Ctrl+C`) and click around. A **Try again** box should appear. Start the server again and press it.

### Checklist for the Vivi update (theme, logo, action row)

1. **Themes and languages:** open every screen (Home, Wishlist, Watch, Purchases, Assistant, Add, an Item page) in light and dark, in English and Norwegian. Text must be readable and nothing should look broken.
2. **Header logo:** the Vivi logo, the name "Vivi" and the subtitle show in the header in both themes.
3. **Favicon:** the Vivi icon shows in the browser tab. Check it with a light and with a dark browser theme.
4. **Empty Home:** with no items (use a spare `WISHLIST_PATH`), the welcome screen shows the logo above the text.
5. **Mark an alternative as purchased:** on an Item page with a report, press **Mark as purchased** on an alternative. The form says which product it records. Save, then look for that product on Wishlist, the Item page, Purchases and Home.
6. **Hide and show:** press **Remove** on an alternative, confirm, and check it is gone and the hidden note shows. Press **Show hidden options** and check it is back.
7. **Theme is remembered:** switch the theme, reload the page (F5), and the theme stays.

## Files in `src/shopping_agent/web` (dashboard)

| File | What it does |
|---|---|
| `__main__.py` | Starts the dashboard on `127.0.0.1` (`python -m shopping_agent.web`) |
| `app.py` | Builds the web app and connects the parts |
| `security.py` | Only allows requests from your own computer |
| `errors.py` | One shape for error answers, with the field names |
| `routes_misc.py` | Texts and language routes |
| `routes_wishlist.py` | Wishlist and Item routes |
| `routes_research.py`, `jobs.py` | Starts one research at a time and reports its progress |
| `routes_purchases.py` | Home, Watch and Purchases routes |
| `chat.py` | The Assistant (no tools, answers from saved data) |
| `static/` | The screens: `index.html`, `style.css`, `app.js`, `api.js`, `dom.js`, `i18n.js`, `components.js` and `views/` (home, add, wishlist, item, purchases, watch, assistant) |

Other new files in `src/shopping_agent`: `jsonio.py` (safe JSON read and write), `report_store.py`, `purchase_store.py`, `verdict.py` (verdict rules), `summary.py` (home lists and totals) and `ui_texts.py` (English and Norwegian screen texts).

## Files in `src/shopping_agent`

| File | What it does |
|---|---|
| `__main__.py` | Lets you start the app with `python -m shopping_agent` |
| `main.py` | The terminal chat and the commands |
| `config.py` | Reads settings from `.env` (region, model id, wishlist path) |
| `texts.py` | Every message shown to the user |
| `models.py` | Data shapes: wishlist item, option, research result |
| `validation.py` | Checks what you type (name, link, budget, priority, timeline) |
| `wishlist_store.py` | Saves and loads the wishlist JSON file safely |
| `research.py` | Builds the Claude agent and runs the research (with one retry) |
| `verify.py` | The program's own checks: store links are not comparison sites, prices are written on the store page, check time |
| `preferences.py` | Saves and loads your language choice (`data/preferences.json`) |
| `tools.py` | Web tools for the agent: `search_web` and `read_page` (read-only) |
| `report.py` | Budget check, report checking and report printing |

## Web search

Search uses the free `ddgs` package. It needs no API key. No paid service will be added without asking you first.

## What it does not do (yet)

- It does not buy anything or send anything. It has no such tools.
- It has no price history yet, so it cannot say if you should buy now or wait.
- Prices come from store pages at the time shown in the report and may have changed.

## Planned for later versions

- Daily price monitoring
- Price history and "buy now or wait" advice
- Notifications
- AI reading of receipts (receipt upload itself is done)
- Receipt search
- Manuals and YouTube help
- Deployment on AWS AgentCore
- Watch screen with automatic monitoring

## Troubleshooting

| Problem | What to do |
|---|---|
| `AccessDenied` or a message that your account is being verified | Enable the Claude model in the Bedrock console for eu-central-1. If you just submitted the Anthropic form, wait until your account is verified and try again. |
| Credentials error or "token expired" | Your login ran out. Run `aws login` again (or `aws sso login`), then check with `aws sts get-caller-identity`. If you use a profile, check `AWS_PROFILE` in `.env`. |
| "Your session has expired" | Run `aws login`, then check with `aws sts get-caller-identity`. |
| A message about the Anthropic use case form | Fill in the Anthropic use-case form in the Bedrock console, wait until your account is verified, then try again. |
| Invalid model id or "on-demand throughput isn't supported" | Use the inference profile id that starts with `eu.`, for example `eu.anthropic.claude-sonnet-4-6`, in `BEDROCK_MODEL_ID`. |
| Search gives empty results | Try `research` again after a minute, or make the product name more specific. The free search sometimes returns nothing. |
| Dashboard: "Your session has expired" | Run `aws login`, then press the button again. |
| Dashboard: a message about the Anthropic use case form | Fill in the form in the Bedrock console and wait until your account is verified. |
| Dashboard: "port already in use" | Another program uses port 8000. Set `DASHBOARD_PORT=8001` in `.env` and start again. |
| "The wishlist file could not be read" | `data/wishlist.json` is not valid JSON. The app did not change it. Fix or move the file, then start again. |
