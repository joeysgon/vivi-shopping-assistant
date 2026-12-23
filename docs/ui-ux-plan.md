# UI/UX Plan: Personal Purchasing Dashboard

This is the design plan written before the dashboard was built. The built app (Vivi) follows it, with the changes listed at the end.

## 1. Design idea

The app should feel like a **personal finance app for purchases**, not a shop. No product grids, no banners, no "sale!" colours, no pressure to buy. It helps you decide, and it keeps your records.

The Home screen answers three questions in the first 5 seconds:

| Question | Home section | What it shows |
|---|---|---|
| What am I planning to buy? | **Planning** | Wishlist items with budget, current best price and a small status |
| Which products are worth buying now? | **Worth a look now** | Only items with a real opportunity: at or under budget, or a better alternative |
| What have I already purchased? | **Purchased** | Latest purchases and the total spent this year |

If nothing is worth buying, the second section says so calmly: "Nothing needs your attention today."

## 2. Principles

1. **Decision first, products second.** Show a verdict and a reason before specs.
2. **Honest numbers.** Every price shows where it came from and when it was checked. No invented prices.
3. **Calm colour.** Neutral background. Colour only carries meaning.
4. **The AI is a helper inside each screen.** Every item has "Ask about this", which opens the chat already knowing the item.
5. **The user decides.** The app never buys anything.
6. **Mobile first, one thumb.** Main actions in the lower half of the screen.
7. **Norwegian and English from day one.** NOK with a space as thousands separator: `8 000 kr`.

## 3. Navigation

Five tabs: **Home, Wishlist, Price Watch, Purchases, Assistant**. "Discover" is not a tab: research happens when you add an item, and the result lives on the item page. On a wide screen the tabs become a left side bar.

## 4. Screens

- **Home:** Worth a look now, Planning (max 3, then "See all"), Purchased (max 3 and the yearly total), and a "+" button to add an item.
- **Add item (3 steps):** what you want (link or name), budget and needs, priority and timing. Research runs in the background with visible progress.
- **Item page:** verdict card, price strip with a budget progress bar, option cards (your product first, then at least 3 alternatives), requirements, recommendation, and "Prices read from store pages. Last checked ...".
- **Price Watch:** monitored items sorted by opportunity (monitoring is planned for a later version).
- **Purchases:** search and filters, purchase details, and later receipts, manuals and video help.
- **Assistant:** chat with context chips, suggested prompts, and answers that use only saved data.

## 5. Trust and honesty

| Situation | What the UI does |
|---|---|
| Price could not be verified | "Price unknown", no guess |
| Price is old | Amber label "Checked 3 days ago" |
| Fewer than 3 suitable alternatives | Says so, and why |
| AI is unsure | Careful wording, never a promise about future prices |

## 6. Visual style

Warm off-white background, white cards, soft 16 px corners, one calm teal accent. Status colours: green (at or under budget), amber (close, stale), blue (info), grey (wait, unknown). Red only for errors, never for "expensive". Text contrast at least 4.5:1, touch targets at least 44 px, status never shown by colour alone.

## 7. Build phases

| Phase | UI |
|---|---|
| MVP (terminal) | The printed report is the first draft of the item page |
| Phase 1 (web) | Add item, Wishlist, Item page, basic Assistant |
| Phase 2 | Worth a look now, Price Watch, charts, notifications |
| Phase 3 | Purchases with receipts |
| Phase 4 | Manuals and video help |

## What changed when it was built

- The app got the name **Vivi**, a logo, and a light / dark theme.
- The language buttons sit under the Assistant tab.
- Every product card has its own action row: Mark as purchased, Ask the assistant about this, Edit, Remove.
- Any researched alternative can be marked as purchased, and the exact product is recorded.