# How Vivi was built

Vivi is an AI shopping assistant for the Norwegian market. It was built step by step with [Kiro](https://kiro.dev) spec-driven development, the [Strands Agents SDK](https://strandsagents.com) and Claude on Amazon Bedrock (region eu-central-1).

## The approach

Every step started with a written spec before any code:

1. **Requirements:** what the app must do, as short testable rules.
2. **Design:** how it is built, including the "correctness properties" that tests check.
3. **Tasks:** a step-by-step build list. Kiro ran the tasks one by one and tested each step.

All four specs are in [`.kiro/specs`](../.kiro/specs):

| Spec | What it built |
|---|---|
| [`shopping-assistant-mvp`](../.kiro/specs/shopping-assistant-mvp) | The terminal app: wishlist, AI research of Norwegian stores, 3+ alternatives, budget fit, recommendation |
| [`shopping-dashboard-ui`](../.kiro/specs/shopping-dashboard-ui) | The local web dashboard: Home, Wishlist, Item page, Purchases, Watch, Assistant chat |
| [`vivi-ui-update`](../.kiro/specs/vivi-ui-update) | The Vivi name and logo, light and dark theme, actions on every product card, buying an alternative |
| [`receipt-vault`](../.kiro/specs/receipt-vault) | Receipt upload for purchases: add, view, download, replace and delete, stored only on your computer |

The UI/UX plan written before the dashboard is in [`ui-ux-plan.md`](ui-ux-plan.md).

## The steps, in order

1. **MVP in the terminal.** Add a product with a link, budget and requirements. The agent reads the page, searches Norwegian stores with a free search tool, and returns at least 3 alternatives with price, store, link, pros, cons and budget fit, plus a short recommendation.
2. **First live test and fixes (Update 1).** The first run linked to price comparison sites, had one wrong price and an invented "checked" date. Fix: the program now saves every page the AI reads, accepts only links to the store's own page, confirms each price on that page, and records the real check time. English and Norwegian were added.
3. **Speed and øre prices (Update 2).** One run took 20 minutes. Fix: a time limit, a cap on searches and page reads, and progress lines. Prices with øre (7 669,90) are now confirmed. The same research then took about 2 minutes.
4. **Web dashboard.** A local web app on top of the same engine. Code, not the AI, calculates verdicts and totals. The chat has no tools, so it can only use saved data and never buys anything.
5. **Vivi update.** Name and logo, light and dark theme, language buttons under the Assistant tab, an action row on every product card, and any alternative can be marked as purchased.
6. **Receipts.** Each purchase can keep one receipt (PDF, JPG, PNG or WebP, up to 10 MB). The file type is decided from the file's first bytes, never from its name. Files stay in `data/receipts/` on the user's computer, are never sent to the AI and are never pushed to GitHub. A purchase can show "Receipt saved" or "Receipt file missing", and the receipt can be viewed, downloaded, replaced and deleted.

## Design rules that stayed the same

- **The program checks facts, the AI does not get trusted for them.** Budget fit, verdicts, totals and price confirmation are plain Python code.
- **Never invent data.** A price that cannot be confirmed on the store page is shown as unknown.
- **Secrets stay out of the code.** Settings live in `.env` (not in git), and AWS credentials are found by the AWS SDK.
- **The app never buys anything.**

## Tests

About 580 automatic tests, including property-based tests with [Hypothesis](https://hypothesis.readthedocs.io), plus a Node and jsdom render check that draws every screen in both languages and both themes. Run them with `uv run pytest`.

## Planned next

Daily price monitoring and price history, "buy now or wait" advice, notifications, AI reading and search of receipts, manuals and YouTube help, and deployment on Amazon Bedrock AgentCore.