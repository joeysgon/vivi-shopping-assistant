// home.js - the Home screen (#/home).
// Shows: worth a look now, planning (up to 3), purchased (up to 3).
// It only reads data. It never starts research.
import { el, clear } from "/dom.js";
import { apiGet } from "/api.js";
import { t, priorityWord } from "/i18n.js";
import {
  card, sectionTitle, logo, loadingBox, errorBox, verdictBadge, reasonText,
  priceLabelText, receiptBadge,
} from "/components.js";

// Load the small CSS file for the welcome logo (only once).
function loadLogoStyle() {
  if (document.querySelector('link[href="/views/home-logo.css"]')) return;
  document.head.appendChild(el("link", {
    attrs: { rel: "stylesheet", href: "/views/home-logo.css" },
  }));
}

// A link that looks like a button (links are normal <a href="#/...">).
function linkButton(label, href, variant = "secondary") {
  return el("a", { class: "btn btn-" + variant, text: label, attrs: { href } });
}

// One "worth a look" entry.
function worthCard(entry) {
  const id = encodeURIComponent(entry.item_id);
  return el("article", { class: "card option-card" },
    el("h3", { text: entry.name }),
    el("p", { text: entry.option_name + " · " + entry.store_name }),
    el("p", { class: "price", text: entry.price_display }),
    el("p", { text: t("home_discount", { percent: entry.discount_percent }) }),
    entry.price_label ? el("p", { class: "muted", text: priceLabelText(entry.price_label) }) : null,
    el("div", { class: "actions" },
      linkButton(t("home_see_comparison"), "#/item/" + id, "primary"),
      linkButton(t("home_ask_about"), "#/assistant?item=" + id)));
}

function worthSection(list) {
  const body = list.length
    ? list.map(worthCard)
    : [el("p", { class: "muted", text: t("nothing_needs_attention") })];
  return el("section", {}, sectionTitle(t("section_worth_a_look")), body);
}

function planningRow(item) {
  return el("li", { class: "card" },
    el("h3", { text: item.name }),
    el("p", { class: "muted", text: t("price_budget_label") + ": " + item.budget_display +
      " · " + t("field_priority") + ": " + priorityWord(item.priority) }),
    item.best_price_display
      ? el("p", { text: t("price_best_label") + ": " + item.best_price_display })
      : null,
    verdictBadge(item.verdict),
    " ",
    reasonText(item.verdict));
}

function planningSection(list) {
  return el("section", {},
    sectionTitle(t("section_planning")),
    list.length
      ? el("ul", { class: "plain-list" }, list.slice(0, 3).map(planningRow))
      : el("p", { class: "muted", text: t("planning_empty") }),
    linkButton(t("home_view_all"), "#/wishlist"));
}

function purchaseRow(record) {
  return el("li", { class: "card" },
    el("h3", { text: record.product_name }),
    el("p", { class: "muted", text: record.store_name + " · " + record.purchased_on }),
    el("p", { text: record.price_display }),
    // Badge when a receipt exists, otherwise a link to add one on the Purchases screen.
    record.receipt
      ? receiptBadge(record)
      : el("a", {
        class: "btn btn-secondary", text: t("home_add_receipt"),
        attrs: { href: "#/purchases?receipt=" + encodeURIComponent(record.id) },
      }));
}

function purchasedSection(purchased) {
  const recent = purchased.recent || [];
  return el("section", {},
    sectionTitle(t("section_purchased")),
    recent.length
      ? el("ul", { class: "plain-list" }, recent.slice(0, 3).map(purchaseRow))
      : el("p", { class: "muted", text: t("purchases_empty") }),
    el("p", { class: "total", text: t("purchases_total_year", { year: purchased.year }) +
      ": " + purchased.year_total_display }),
    linkButton(t("home_view_all"), "#/purchases"));
}

// The round "+" button that is always visible.
function fab() {
  return el("a", {
    class: "fab btn btn-primary",
    text: "+",
    attrs: { href: "#/add", "aria-label": t("add_item_button") },
  });
}

export async function render(container, params) {
  clear(container);
  container.appendChild(loadingBox());
  let data;
  try {
    data = await apiGet("/api/home");
  } catch (error) {
    clear(container);
    container.appendChild(errorBox(error, () => render(container, params)));
    return;
  }
  clear(container);

  // No products at all: welcome screen with one big button.
  if (!data.has_items) {
    loadLogoStyle();
    // Same classes as emptyState(), plus the logo above the title.
    container.appendChild(el("div", { class: "empty-state card" },
      logo(64),
      el("h2", { class: "empty-title", text: t("welcome_title") }),
      el("p", { class: "muted", text: t("welcome_text") }),
      linkButton(t("welcome_next"), "#/add", "primary")));
    container.appendChild(fab());
    return;
  }

  container.appendChild(el("h1", { text: t("tab_home") }));
  container.appendChild(worthSection(data.worth_a_look || []));
  container.appendChild(planningSection(data.planning || []));
  container.appendChild(purchasedSection(data.purchased || {}));
  container.appendChild(fab());
}
