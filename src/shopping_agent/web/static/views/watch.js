// watch.js - the Watch screen (#/watch).
// Price monitoring is not built yet, so this only lists the wishlist items
// with the date of their last report.
import { el, clear } from "/dom.js";
import { t } from "/i18n.js";
import { apiGet } from "/api.js";
import { card, emptyState, loadingBox, errorBox, staleNote } from "/components.js";

export async function render(container) {
  clear(container);
  container.appendChild(el("h1", { class: "page-title", text: t("watch_title") }));
  const content = el("div", {});
  container.appendChild(content);
  let alive = true;

  async function load() {
    clear(content);
    content.appendChild(loadingBox());
    let data;
    try {
      data = await apiGet("/api/watch");
    } catch (error) {
      if (!alive) return;
      clear(content);
      content.appendChild(errorBox(error, load));
      return;
    }
    if (!alive) return;
    clear(content);
    // A calm info card with the "planned for a later version" message.
    content.appendChild(card(el("p", { text: t("watch_message") })));

    if (!data.items.length) {
      content.appendChild(emptyState(
        t("wishlist_empty"),
        "",
        el("a", { class: "btn btn-primary", text: t("watch_add"), attrs: { href: "#/add" } })));
      return;
    }
    content.appendChild(el("ul", { class: "plain-list" }, data.items.map((item) => el("li", {},
      card(
        el("h3", {}, el("a", { text: item.name, attrs: { href: "#/item/" + encodeURIComponent(item.id) } })),
        el("p", { class: "muted", text: item.last_report_at
          ? t("watch_last_report", { date: String(item.last_report_at).slice(0, 10) })
          : t("watch_no_report") }),
        // staleNote needs a day count; the list only knows "stale", so use the report age.
        item.stale ? staleNote(daysSince(item.last_report_at)) : null)))));
  }

  await load();
  return () => { alive = false; };
}

// Whole days between an ISO date-time and now.
function daysSince(isoText) {
  const then = new Date(isoText).getTime();
  if (!Number.isFinite(then)) return "";
  return Math.max(0, Math.floor((Date.now() - then) / 86400000));
}
