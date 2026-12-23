// item.js - the Item screen (#/item/<id>): verdict, prices, option cards,
// recommendation, research, edit, remove, mark as purchased.
// All server text goes through el() (textContent). Store links use externalLink().
import { el, clear, externalLink } from "/dom.js";
import { apiGet, apiPost, apiPut, apiDelete } from "/api.js";
import { t, formatKr, priorityWord, timelineWord } from "/i18n.js";
import {
  button, card, sectionTitle, errorBox, loadingBox, verdictBadge, reasonText,
  progressBar, priceLabelText, staleNote, formField, fieldError, confirmDialog,
  receiptPanel,
} from "/components.js";

const PRIORITIES = ["Low", "Medium", "High"];
const TIMELINES = ["ASAP", "within 3 months", "within 6 months", "no rush"];

// Module state per item id, so a language switch (which calls render again)
// does not lose typed values or opened cards.
const states = new Map();

function stateFor(id) {
  if (!states.has(id)) {
    states.set(id, {
      editOpen: false, edit: null, editErrors: {}, editMessage: "",
      purchaseOpen: false, purchase: null, purchaseErrors: {}, purchaseMessage: "", statusMessage: "",
      openCards: new Set(),
    });
  }
  return states.get(id);
}

export async function render(container, params) {
  const id = params.id;
  const state = stateFor(id);
  let stopped = false;   // set by the cleanup function
  let pollTimer = null;
  let item = null;

  // ----- small helpers -----

  const root = el("div", { class: "item-view" });
  const css = el("link", { attrs: { rel: "stylesheet", href: "/views/wishlist-item.css" } });
  const actionsCss = el("link", { attrs: { rel: "stylesheet", href: "/views/item-actions.css" } });
  clear(container);
  container.appendChild(css);
  container.appendChild(actionsCss);
  container.appendChild(root);

  function stopPolling() {
    if (pollTimer !== null) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
  }

  const apiPath = "/api/wishlist/" + encodeURIComponent(id);

  // ----- research area (updates alone while polling) -----

  const researchArea = el("div", { class: "item-research" });

  function drawResearch(status, failedMessage, errorObj) {
    clear(researchArea);
    const running = !!status && status.state === "running";
    const hasReport = !!(item && item.report);
    const label = hasReport ? t("btn_research_again") : t("btn_research_now");
    const btn = button(label, {
      variant: "primary", disabled: running,
      onClick: hasReport ? askAndResearch : startResearch,
    });
    if (!hasReport) btn.classList.add("btn-big");
    researchArea.appendChild(btn);
    if (running) {
      researchArea.appendChild(el("p", { class: "muted", text: t("item_research_running") }));
      const lines = status.progress_lines || [];
      researchArea.appendChild(el("h3", { class: "visually-hidden", text: t("item_progress_title") }));
      researchArea.appendChild(el("ul", { class: "progress-lines", attrs: { "aria-live": "polite" } },
        lines.map((line) => el("li", { text: line }))));
    }
    if (failedMessage) {
      researchArea.appendChild(errorBox({ message: failedMessage }));
      researchArea.appendChild(el("p", { class: "muted", text: t("research_kept_old") }));
    }
    if (errorObj) researchArea.appendChild(errorBox(errorObj));
  }

  async function askAndResearch() {
    const ok = await confirmDialog(t("confirm_research_again"), t("btn_research_again"));
    if (ok) startResearch();
  }

  async function startResearch() {
    try {
      await apiPost(apiPath + "/research");
    } catch (error) {
      // 409 = another research is running: the server message says so.
      drawResearch(null, "", error);
      return;
    }
    window.dispatchEvent(new CustomEvent("research-started"));
    drawResearch({ state: "running", progress_lines: [] });
    schedulePoll();
  }

  function schedulePoll() {
    stopPolling();
    if (stopped) return;
    pollTimer = setTimeout(pollStatus, 2000);
  }

  async function pollStatus() {
    pollTimer = null;
    if (stopped) return;
    let status;
    try {
      status = await apiGet("/api/research/status");
    } catch (e) {
      schedulePoll(); // server may be busy: try again
      return;
    }
    if (stopped) return;
    const mine = status.item_id === id;
    if (mine && status.state === "running") {
      drawResearch(status);
      schedulePoll();
    } else if (mine && status.state === "done") {
      await load(); // show the new report
    } else if (mine && status.state === "failed") {
      drawResearch(null, t("research_error", { reason: status.error || "" }));
    } else {
      drawResearch(null); // idle or another item: stop polling
    }
  }

  // ----- sections -----

  function header() {
    return el("div", { class: "item-header" },
      el("a", { class: "item-back", text: "\u2190 " + t("item_back"), attrs: { href: "#/wishlist" } }),
      el("h1", { class: "view-title", text: item.name }),
      item.report ? null : actionRow({ kind: "item" }));
  }

  // The four actions for one product (or for the whole item when there is no report).
  function actionRow(target) {
    const option = target.option || null;
    let about = "";
    if (target.kind === "option") {
      about = "&about=" + encodeURIComponent(option.name + " (" + (option.store_name || "") + ")");
    }
    return el("div", { class: "action-row", attrs: { role: "group", "aria-label": t("item_actions_label") } },
      item.status !== "purchased"
        ? button(t("btn_mark_purchased"), { onClick: () => openPurchase(target) }) : null,
      el("a", { class: "btn btn-secondary", text: t("item_ask_assistant"),
        attrs: { href: "#/assistant?item=" + encodeURIComponent(id) + about } }),
      button(t("btn_edit"), { onClick: openEdit }),
      button(t("btn_remove"), {
        variant: "danger",
        onClick: target.kind === "option" ? () => hideOption(option) : removeItem,
      }));
  }

  // Open the item edit form and bring it into view.
  function openEdit() {
    state.editOpen = true;
    ensureEdit();
    draw();
    const form = root.querySelector("form.item-form");
    if (form) {
      form.scrollIntoView({ block: "center" });
      const first = form.querySelector("input, textarea, select");
      if (first) first.focus();
    }
  }

  // Hide one alternative (the server keeps it; "Show hidden options" brings it back).
  async function hideOption(option) {
    const ok = await confirmDialog(t("confirm_hide_option", { name: option.name }), t("btn_remove"));
    if (!ok) return;
    try {
      await apiPost(apiPath + "/options/" + encodeURIComponent(option.index) + "/hide", {});
      state.statusMessage = t("item_option_hidden_done");
      state.openCards.delete(option.index);
      await load();
    } catch (error) {
      drawResearch(null, "", error);
    }
  }

  // Bring all hidden options back.
  async function showHidden() {
    try {
      await apiPost(apiPath + "/options/show-all", {});
      state.statusMessage = "";
      await load();
    } catch (error) {
      drawResearch(null, "", error);
    }
  }

  // The bought product, near the top of the page.
  function purchaseCard() {
    const p = item.purchase;
    if (!p) return null;
    return card(
      el("p", { text: t("item_bought_line", { name: p.product_name || item.name, store: p.store_name || "", price: p.price_display || "" }) }),
      p.product_link ? externalLink(p.product_link, t("btn_open_purchase_store"), "btn btn-secondary") : null,
      // The panel shows the badge. After an upload or delete, load the item again to show the new state.
      receiptPanel(p, () => load()));
  }

  // Note about hidden options, with the button that shows them again.
  function hiddenNote() {
    const report = item.report;
    if (!report || !(report.hidden_count > 0)) return null;
    return el("div", { class: "hidden-note" },
      el("p", { class: "muted", text: t("item_hidden_note", { count: report.hidden_count }) }),
      button(t("btn_show_hidden"), { onClick: showHidden }));
  }

  function verdictCard() {
    const info = item.verdict || { verdict: "not_researched" };
    return card(
      el("div", { class: "item-verdict" }, verdictBadge(info), reasonText(info)),
      el("p", { class: "muted", text: t("advice_note") }),
      item.status === "purchased"
        ? el("p", { class: "chip chip-green", text: t("item_purchased_note") }) : null);
  }

  function priceStrip() {
    const strip = item.price_strip || {};
    const bestText = strip.price_display ? strip.price_display : t("price_not_confirmed");
    let label = null;
    if (strip.price_display && item.report) {
      label = el("span", { class: "muted", text: " (" + priceLabelText({ kind: "checked", at: item.report.created_at }) + ")" });
    }
    return card(
      el("div", { class: "price-strip" },
        el("p", {}, el("strong", { text: t("price_best_label") + ": " }),
          el("span", { text: bestText }), label),
        el("p", {}, el("strong", { text: t("price_budget_label") + ": " }),
          el("span", { text: formatKr(strip.budget) })),
        progressBar(strip.progress, t("price_best_label"))));
  }

  function notes() {
    const report = item.report;
    if (!report) return [];
    const nodes = [];
    if (report.stale) nodes.push(staleNote(report.age_days));
    if (report.language_differs) {
      nodes.push(el("div", { class: "stale-note lang-note" },
        el("p", { text: t("language_note") }),
        button(t("language_note_button"), { onClick: startResearch })));
    }
    if (report.cut_short) {
      nodes.push(el("p", { class: "stale-note", text: t("CUT_SHORT_NOTE") }));
    }
    return nodes;
  }

  function topLine(key, list) {
    const first = list && list.length ? list[0] : t("item_none_listed");
    return el("p", { text: t(key, { text: first }) });
  }

  function listBlock(title, list) {
    return el("div", {},
      el("h4", { text: title }),
      list && list.length
        ? el("ul", {}, list.map((entry) => el("li", { text: entry })))
        : el("p", { class: "muted", text: t("item_none_listed") }));
  }

  function optionCard(option) {
    const price = option.price_display ? option.price_display : t("price_not_confirmed");
    const fitWord = t("WORD_" + String(option.budget_fit || "unknown").toUpperCase());
    const detailsId = "opt-" + id + "-" + option.index;

    const details = el("div", { class: "option-details", attrs: { id: detailsId } },
      listBlock(t("REPORT_PROS"), option.pros),
      listBlock(t("REPORT_CONS"), option.cons),
      option.why_consider ? el("p", {}, el("strong", { text: t("REPORT_WHY_CONSIDER") + ": " }), option.why_consider) : null,
      option.better_value ? el("p", {}, el("strong", { text: t("REPORT_BETTER_VALUE") + ": " }), option.better_value) : null,
      option.stock_status ? el("p", {}, el("strong", { text: t("REPORT_STOCK") + ": " }), option.stock_status) : null,
      option.delivery_info ? el("p", {}, el("strong", { text: t("REPORT_DELIVERY") + ": " }), option.delivery_info) : null);

    const toggle = el("button", {
      class: "btn btn-secondary",
      attrs: { type: "button", "aria-expanded": "false", "aria-controls": detailsId,
        "aria-label": t("item_option_details", { name: option.name }) },
    });
    const applyOpen = () => {
      const open = state.openCards.has(option.index);
      details.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      toggle.textContent = open ? t("btn_hide_details") : t("btn_show_details");
    };
    toggle.addEventListener("click", () => {
      if (state.openCards.has(option.index)) state.openCards.delete(option.index);
      else state.openCards.add(option.index);
      applyOpen();
    });
    applyOpen();

    const cardNode = el("article", { class: "option-card" + (option.is_original ? " is-original" : "") },
      actionRow({ kind: option.is_original ? "reference" : "option", option }),
      el("div", { class: "option-head" },
        el("h3", { text: option.name }),
        option.is_original ? el("span", { class: "chip chip-blue", text: t("REPORT_YOUR_PRODUCT") }) : null,
        option.is_recommended ? el("span", { class: "chip chip-green", text: t("REPORT_RECOMMENDED") }) : null,
        option.is_purchased ? el("span", { class: "chip chip-green", text: "\u2713 " + t("item_purchased_badge") }) : null),
      el("p", { class: "option-price" },
        el("strong", { text: price }),
        el("span", { class: "muted", text: " (" + priceLabelText(option.price_label) + ")" })),
      el("p", {}, el("strong", { text: t("REPORT_STORE") + ": " }), option.store_name || ""),
      el("p", {}, el("strong", { text: t("REPORT_FITS_BUDGET") + ": " }), fitWord),
      topLine("item_top_pro", option.pros),
      topLine("item_top_con", option.cons),
      el("div", { class: "option-actions" },
        option.store_link
          ? el("span", { class: "store-link" },
            externalLink(option.store_link, t("btn_open_store"), "btn btn-secondary"),
            el("span", { class: "muted", text: " " + (option.store_name || "") }))
          : null,
        toggle),
      details);
    return cardNode;
  }

  function optionsSection() {
    const report = item.report;
    if (!report) {
      return card(el("p", { class: "muted", text: t("item_no_report") }));
    }
    // Original product first, then the others in the server's order.
    const options = report.options.slice().sort((a, b) => Number(b.is_original) - Number(a.is_original));
    return el("section", { class: "item-options" },
      sectionTitle(t("item_options")),
      hiddenNote(),
      el("div", { class: "option-list" }, options.map(optionCard)));
  }

  function requirementsBlock() {
    return card(
      sectionTitle(t("item_requirements")),
      el("p", { text: item.requirements || t("item_none_listed") }),
      button(t("btn_edit"), { onClick: openEdit }));
  }

  function recommendationBlock() {
    const report = item.report;
    if (!report) return null;
    const recommended = report.options.find((o) => o.is_recommended);
    if (report.recommendation_hidden) {
      return card(
        sectionTitle(t("item_recommendation")),
        el("p", { class: "muted", text: t("item_recommendation_hidden") }),
        button(t("btn_show_hidden"), { onClick: showHidden }));
    }
    return card(
      sectionTitle(t("item_recommendation")),
      recommended
        ? el("p", {}, el("strong", { text: t("item_recommended_option", { name: recommended.name }) }))
        : el("p", { class: "muted", text: t("REPORT_NO_RECOMMENDATION") }),
      report.recommendation ? el("p", { text: report.recommendation }) : null);
  }

  // ----- edit form -----

  function ensureEdit() {
    if (!state.edit) {
      state.edit = {
        name: item.name || "", link: item.link || "", budget: item.budget === null || item.budget === undefined ? "" : String(item.budget),
        requirements: item.requirements || "", priority: item.priority || "Medium", timeline: item.timeline || "no rush",
      };
    }
  }

  function editForm() {
    ensureEdit();
    const e = state.edit;
    const errs = state.editErrors || {};
    const make = (key, labelKey, extra = {}) => {
      const field = formField({ id: "edit-" + key, label: t(labelKey), value: e[key], error: errs[key], ...extra });
      field.input.addEventListener("input", () => { e[key] = field.input.value; });
      field.input.addEventListener("change", () => { e[key] = field.input.value; });
      return field.node;
    };
    const form = el("form", { class: "card item-form", attrs: { novalidate: "true" } },
      sectionTitle(t("item_edit_title")),
      make("name", "field_name", { required: true }),
      make("link", "field_link"),
      make("budget", "field_budget", { required: true }),
      make("requirements", "field_requirements", { type: "textarea" }),
      make("priority", "field_priority", { options: PRIORITIES.map((v) => ({ value: v, label: priorityWord(v) })) }),
      make("timeline", "field_timeline", { options: TIMELINES.map((v) => ({ value: v, label: timelineWord(v) })) }),
      state.editMessage ? fieldError(state.editMessage) : null,
      el("div", { class: "form-actions" },
        button(t("btn_save"), { variant: "primary", type: "submit" }),
        button(t("btn_cancel"), { onClick: () => { state.editOpen = false; state.edit = null; state.editErrors = {}; state.editMessage = ""; draw(); } })));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        item = await apiPut(apiPath, { ...state.edit });
        state.editOpen = false; state.edit = null; state.editErrors = {}; state.editMessage = "";
        draw();
      } catch (error) {
        state.editErrors = error.fields || {};
        state.editMessage = Object.keys(state.editErrors).length ? t("error_fix_fields") : error.message;
        draw();
      }
    });
    return form;
  }

  // ----- purchase form -----

  async function openPurchase(target) {
    const option = target && target.option ? target.option : null;
    const optionIndex = option ? option.index : null;
    const optionName = option ? option.name : "";
    state.purchaseOpen = true;
    // A different product than the open form: start again with its own defaults.
    if (state.purchase && (state.purchase.option_index ?? null) !== optionIndex) state.purchase = null;
    if (!state.purchase) {
      state.purchase = { store_name: "", price: "", purchased_on: "", option_index: optionIndex, option_name: optionName };
      state.purchaseErrors = {};
      state.purchaseMessage = "";
      try {
        const query = optionIndex === null ? "" : "?option_index=" + encodeURIComponent(optionIndex);
        const d = await apiGet(apiPath + "/purchase-defaults" + query);
        state.purchase = {
          store_name: d.store_name || "",
          price: d.price === null || d.price === undefined ? "" : String(d.price),
          purchased_on: d.purchased_on || "",
          option_index: optionIndex,
          option_name: optionName,
        };
      } catch (error) {
        state.purchaseMessage = error.message;
      }
    }
    if (stopped) return;
    draw();
    const form = root.querySelector("form.item-form");
    if (form) form.scrollIntoView({ block: "center" });
  }

  function purchaseForm() {
    const p = state.purchase;
    const errs = state.purchaseErrors || {};
    const make = (key, labelKey, extra = {}) => {
      const field = formField({ id: "buy-" + key, label: t(labelKey), value: p[key], error: errs[key], required: true, ...extra });
      field.input.addEventListener("input", () => { p[key] = field.input.value; });
      return field.node;
    };
    const form = el("form", { class: "card item-form", attrs: { novalidate: "true" } },
      sectionTitle(t("purchase_form_title")),
      p.option_index !== null && p.option_index !== undefined
        ? el("p", { text: t("item_recording_option", { name: p.option_name }) }) : null,
      el("p", { class: "muted", text: t("purchase_note") }),
      make("store_name", "field_store"),
      make("price", "field_price"),
      make("purchased_on", "field_date", { type: "date" }),
      state.purchaseMessage ? fieldError(state.purchaseMessage) : null,
      el("div", { class: "form-actions" },
        button(t("btn_save"), { variant: "primary", type: "submit" }),
        button(t("btn_cancel"), { onClick: () => { state.purchaseOpen = false; state.purchaseErrors = {}; state.purchaseMessage = ""; draw(); } })));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const body = {
          store_name: state.purchase.store_name,
          price: state.purchase.price,
          purchased_on: state.purchase.purchased_on,
        };
        // Only a chosen product sends option_index.
        if (state.purchase.option_index !== null && state.purchase.option_index !== undefined) {
          body.option_index = state.purchase.option_index;
        }
        const newRecord = await apiPost(apiPath + "/purchase", body);
        state.purchaseOpen = false; state.purchase = null; state.purchaseErrors = {}; state.purchaseMessage = "";
        // The Purchases screen then asks "Add your receipt?" for this new purchase.
        location.hash = "#/purchases?receipt=" + encodeURIComponent(newRecord.id);
      } catch (error) {
        state.purchaseErrors = error.fields || {};
        state.purchaseMessage = Object.keys(state.purchaseErrors).length ? t("error_fix_fields") : error.message;
        draw();
      }
    });
    return form;
  }

  // ----- remove -----

  async function removeItem() {
    const ok = await confirmDialog(t("confirm_remove_item", { name: item.name }), t("btn_remove"));
    if (!ok) return;
    try {
      await apiDelete(apiPath);
      states.delete(id);
      location.hash = "#/wishlist";
    } catch (error) {
      drawResearch(null, "", error);
    }
  }

  // ----- draw everything -----

  function draw() {
    clear(root);
    const hasReport = !!item.report;
    root.appendChild(header());
    root.appendChild(verdictCard());
    const bought = purchaseCard();
    if (bought) root.appendChild(bought);
    if (state.statusMessage) {
      root.appendChild(el("p", { class: "muted", attrs: { role: "status" }, text: state.statusMessage }));
    }
    if (!hasReport) root.appendChild(researchArea); // big button right under "Not researched"
    root.appendChild(priceStrip());
    for (const node of notes()) root.appendChild(node);
    root.appendChild(optionsSection());
    root.appendChild(requirementsBlock());
    const recommendation = recommendationBlock();
    if (recommendation) root.appendChild(recommendation);
    if (hasReport) {
      root.appendChild(el("p", { class: "muted", text: t("PRICE_NOTE") }));
      root.appendChild(researchArea);
    }
    if (state.editOpen) root.appendChild(editForm());
    if (state.purchaseOpen && state.purchase) root.appendChild(purchaseForm());
  }

  async function load() {
    stopPolling();
    try {
      item = await apiGet(apiPath);
    } catch (error) {
      if (stopped) return;
      clear(root);
      root.appendChild(el("a", { class: "item-back", text: "\u2190 " + t("item_back"), attrs: { href: "#/wishlist" } }));
      root.appendChild(errorBox(error, load));
      return;
    }
    if (stopped) return;
    draw();
    drawResearch(null);
    // Is a research for this item already running? Then show it and keep polling.
    try {
      const status = await apiGet("/api/research/status");
      if (!stopped && status.item_id === id && status.state === "running") {
        drawResearch(status);
        schedulePoll();
      }
    } catch (e) {
      // the progress display is optional
    }
  }

  clear(root);
  root.appendChild(loadingBox());
  await load();

  // Cleanup: stop the timer when the user leaves the screen.
  return () => {
    stopped = true;
    stopPolling();
  };
}
