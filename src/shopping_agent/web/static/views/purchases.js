// purchases.js - the Purchases screen (#/purchases).
// Shows what the user bought: totals per year, search, store filter, edit and delete.
// Each purchase can have one receipt attached (add, view, download, replace, delete).
// Nothing here buys anything.
// "#/purchases?receipt=<id>" shows an "Add your receipt?" card for that purchase.
import { el, clear, externalLink, safeUrl } from "/dom.js";
import { t } from "/i18n.js";
import { apiGet, apiPut, apiDelete } from "/api.js";
import {
  button, card, sectionTitle, emptyState, loadingBox, errorBox, formField, fieldError, confirmDialog,
  receiptPanel,
} from "/components.js";

// Kept at module level so a language switch (which calls render again) loses nothing.
const state = {
  search: "",
  store: "",
  editingId: null,
  draft: { store_name: "", price: "", purchased_on: "" },
  deleted: false, // show the "back on the wishlist" note after a delete
};

export async function render(container, params) {
  clear(container);
  // Id from "?receipt=<id>" (null when missing).
  const promptId = params && params.query ? params.query.get("receipt") : null;
  const message = el("p", { class: "muted", attrs: { role: "status" }, text: state.deleted ? t("purchases_deleted_back") : "" });
  const content = el("div", {});
  container.appendChild(el("h1", { class: "page-title", text: t("purchases_title") }));
  container.appendChild(message);
  container.appendChild(content);
  let alive = true;

  // Fetch the list with the current search and store filter, then draw it.
  async function load() {
    clear(content);
    content.appendChild(loadingBox());
    let data;
    try {
      const query = "?q=" + encodeURIComponent(state.search) + "&store=" + encodeURIComponent(state.store);
      data = await apiGet("/api/purchases" + query);
    } catch (error) {
      if (!alive) return;
      clear(content);
      content.appendChild(errorBox(error, load));
      return;
    }
    if (!alive) return;
    draw(data);
  }

  function draw(data) {
    clear(content);
    const filtering = state.search !== "" || state.store !== "";
    const prompted = promptId ? (data.records || []).find((r) => r.id === promptId) : null;
    if (prompted) content.appendChild(receiptPrompt(prompted));
    content.appendChild(filterForm(data.stores || []));

    if (!data.records.length && !filtering && !(data.stores || []).length) {
      content.appendChild(emptyState(
        t("purchases_empty"),
        t("purchases_empty_next"),
        el("a", { class: "btn btn-primary", text: t("purchases_empty_link"), attrs: { href: "#/wishlist" } })));
      return;
    }

    // Totals per year, newest year first.
    const years = Object.keys(data.totals_display || {}).sort().reverse();
    if (years.length) {
      content.appendChild(card(
        sectionTitle(t("purchases_total_all")),
        el("ul", { class: "plain-list" }, years.map((year) =>
          el("li", {},
            el("span", { text: t("purchases_total_year", { year }) + ": " }),
            el("strong", { text: data.totals_display[year] }))))));
    }

    if (!data.records.length) {
      content.appendChild(el("p", { class: "muted", text: t("purchases_no_match") }));
      return;
    }
    content.appendChild(el("ul", { class: "plain-list" },
      data.records.map((record) => el("li", {}, recordCard(record)))));
  }

  // "Add your receipt?" card. Both buttons leave the query out of the address.
  function receiptPrompt(record) {
    const leave = () => { location.hash = "#/purchases"; };
    return card(
      el("h2", { text: t("receipt_add_prompt_title") }),
      el("p", { text: t("receipt_add_prompt_text") }),
      el("p", { class: "muted", text: record.product_name + " · " + record.store_name }),
      receiptPanel(record, leave),
      el("div", { class: "row-actions" }, button(t("btn_not_now"), { onClick: leave })));
  }

  // Search box and store filter. Submitting (or changing the select) fetches again.
  function filterForm(stores) {
    const search = formField({ id: "purchases-search", label: t("purchases_search"), type: "search", value: state.search });
    const options = [{ value: "", label: t("purchases_filter_all") }]
      .concat(stores.map((s) => ({ value: s, label: s })));
    const storeSelect = formField({ id: "purchases-store", label: t("purchases_filter_store"), value: state.store, options });
    search.input.addEventListener("input", () => { state.search = search.input.value; });
    const apply = () => {
      state.search = search.input.value;
      state.store = storeSelect.input.value;
      state.deleted = false;
      message.textContent = "";
      load();
    };
    storeSelect.input.addEventListener("change", apply);
    return el("form", { class: "card purchases-filter", on: { submit: (e) => { e.preventDefault(); apply(); } } },
      search.node, storeSelect.node,
      button(t("purchases_search_button"), { type: "submit", variant: "secondary" }));
  }

  function recordCard(record) {
    if (state.editingId === record.id) return editForm(record);
    return card(
      el("h3", { text: record.product_name }),
      el("p", { class: "muted", text: record.store_name + " · " + record.purchased_on }),
      el("p", {}, el("strong", { text: record.price_display })),
      // After an upload or delete, load the list again (search and filter stay).
      receiptPanel(record, () => load()),
      // Only records that remember a store link get the button (externalLink checks http/https).
      safeUrl(record.product_link)
        ? externalLink(record.product_link, t("btn_open_purchase_store"), "btn btn-secondary")
        : null,
      el("div", { class: "row-actions" },
        button(t("btn_edit"), { onClick: () => startEdit(record) }),
        button(t("purchases_delete"), { variant: "danger", onClick: () => remove(record) })));
  }

  function startEdit(record) {
    state.editingId = record.id;
    state.draft = { store_name: record.store_name, price: String(record.price), purchased_on: record.purchased_on };
    load();
  }

  // Inline edit form. Server messages for each field come from error.fields.
  function editForm(record, errors = {}) {
    const store = formField({ id: "edit-store", label: t("field_store"), value: state.draft.store_name, required: true, error: errors.store_name });
    const price = formField({ id: "edit-price", label: t("field_price"), type: "number", value: state.draft.price, required: true, error: errors.price });
    const day = formField({ id: "edit-date", label: t("field_date"), type: "date", value: state.draft.purchased_on, required: true, error: errors.purchased_on });
    const remember = () => {
      state.draft = { store_name: store.input.value, price: price.input.value, purchased_on: day.input.value };
    };
    [store, price, day].forEach((f) => f.input.addEventListener("input", remember));
    const general = el("div", {});
    const form = el("form", { class: "card", on: { submit: async (e) => {
      e.preventDefault();
      remember();
      try {
        await apiPut("/api/purchases/" + encodeURIComponent(record.id), {
          store_name: state.draft.store_name,
          price: state.draft.price === "" ? null : Number(state.draft.price),
          purchased_on: state.draft.purchased_on,
        });
        state.editingId = null;
        load();
      } catch (error) {
        if (error.fields && Object.keys(error.fields).length) {
          form.replaceWith(editForm(record, error.fields));
        } else {
          clear(general);
          general.appendChild(fieldError(error.message));
        }
      }
    } } },
      el("h3", { text: record.product_name }),
      store.node, price.node, day.node, general,
      el("div", { class: "row-actions" },
        button(t("btn_save"), { type: "submit", variant: "primary" }),
        button(t("btn_cancel"), { onClick: () => { state.editingId = null; load(); } })));
    return form;
  }

  async function remove(record) {
    // Warn that the receipt goes too, when there is one.
    const question = record.receipt ? t("confirm_remove_purchase_with_receipt") : t("confirm_remove_purchase");
    const ok = await confirmDialog(question, t("purchases_delete"));
    if (!ok) return;
    try {
      await apiDelete("/api/purchases/" + encodeURIComponent(record.id));
      state.deleted = true;
      message.textContent = t("purchases_deleted_back");
      load();
    } catch (error) {
      content.prepend(errorBox(error));
    }
  }

  await load();
  return () => { alive = false; };
}
