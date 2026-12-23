// wishlist.js - the Wishlist screen (#/wishlist): all items with sort control.
import { el, clear } from "/dom.js";
import { apiGet } from "/api.js";
import { t, priorityWord, timelineWord } from "/i18n.js";
import { emptyState, errorBox, loadingBox, priceLabelText, reasonText, verdictBadge } from "/components.js";

// Module state: the chosen sort survives a language switch (render is called again).
const state = { sort: "priority" };

// One item as a clickable card (a link, so Enter and click both work).
function itemCard(item) {
  const purchased = item.status === "purchased";
  const info = item.verdict || { verdict: "not_researched" };
  const name = item.name;

  const priceText = item.price_display
    ? t("wishlist_best_price", { price: item.price_display })
    : t("price_not_confirmed");
  // A confirmed price is always followed by the server's "checked" label when we have it.
  const priceLine = el("p", { class: "item-price" },
    el("span", { text: priceText }));
  if (item.price_display) {
    // The price was read when the report was made, so show that time as the label.
    const label = item.report_created_at
      ? { kind: "checked", at: item.report_created_at } : { kind: "none" };
    priceLine.appendChild(el("span", { class: "muted", text: " (" + priceLabelText(label) + ")" }));
  }

  const head = el("div", { class: "wi-head" },
    el("h2", { class: "wi-name", text: name }),
    purchased ? el("span", { class: "chip chip-green", text: t("wishlist_purchased") }) : null);

  const badges = el("div", { class: "wi-badges" }, verdictBadge(info), reasonText(info));

  // For a purchased item: one line with the product that was really bought.
  const bought = purchased && item.purchase
    ? el("p", { class: "wi-bought", text: t("item_bought_line", {
      name: item.purchase.product_name || item.name,
      store: item.purchase.store_name || "",
      price: item.purchase.price_display || "",
    }) })
    : null;

  const facts = el("p", { class: "muted wi-facts" },
    el("span", { text: t("wishlist_budget_line", { budget: formatBudget(item) }) }),
    " · ",
    el("span", { text: t("wishlist_priority_line", { word: priorityWord(item.priority) }) }),
    " · ",
    el("span", { text: t("wishlist_timeline_line", { word: timelineWord(item.timeline) }) }));

  return el("li", { class: "wi-row" },
    el("a", {
      class: "card wi-card",
      attrs: { href: "#/item/" + encodeURIComponent(item.id), "aria-label": t("wishlist_open_item", { name }) },
    }, head, bought, facts, badges, priceLine));
}

// Budget text: whole kroner with the item's currency.
function formatBudget(item) {
  const n = Number(item.budget);
  const cur = item.currency === "NOK" || !item.currency ? "kr" : item.currency;
  if (!Number.isFinite(n)) return "";
  const whole = Math.abs(n - Math.round(n)) < 0.005;
  const text = whole ? String(Math.round(n)) : n.toFixed(2).replace(".", ",");
  return text.replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0") + "\u00a0" + cur;
}

function sortControl(onChange) {
  const select = el("select", { class: "input", attrs: { id: "wishlist-sort" } },
    el("option", { text: t("sort_priority"), attrs: { value: "priority" } }),
    el("option", { text: t("sort_created"), attrs: { value: "created" } }));
  select.value = state.sort;
  select.addEventListener("change", () => onChange(select.value));
  return el("div", { class: "form-field wi-sort" },
    el("label", { text: t("sort_label"), attrs: { for: "wishlist-sort" } }), select);
}

export async function render(container, params) {
  // Our own small stylesheet (layout only).
  const css = el("link", { attrs: { rel: "stylesheet", href: "/views/wishlist-item.css" } });

  const addLink = () => el("a", { class: "btn btn-primary", text: t("add_item_button"), attrs: { href: "#/add" } });

  async function draw() {
    clear(container);
    container.appendChild(css);
    container.appendChild(el("h1", { class: "view-title", text: t("tab_wishlist") }));
    const body = el("div", { class: "wi-body" }, loadingBox());
    container.appendChild(sortControl((value) => {
      state.sort = value;
      draw();
    }));
    container.appendChild(body);
    container.appendChild(el("a", {
      class: "fab", text: "+",
      attrs: { href: "#/add", "aria-label": t("add_item_button"), title: t("add_item_button") },
    }));
    try {
      const data = await apiGet("/api/wishlist?sort=" + encodeURIComponent(state.sort));
      clear(body);
      const items = data.items || [];
      if (!items.length) {
        body.appendChild(emptyState(t("wishlist_empty"), "", addLink()));
        return;
      }
      body.appendChild(el("ul", { class: "wi-list" }, items.map(itemCard)));
    } catch (error) {
      clear(body);
      body.appendChild(errorBox(error, draw));
    }
  }

  await draw();
}
