// components.js - shared widgets. Every function returns a DOM node.
// All words come from t(). Text is set with textContent only (see dom.js).
//
// button(label, {onClick, variant: "primary"|"secondary"|"danger", type, ariaLabel, disabled})
// card(...children)                    sectionTitle(text)
// emptyState(title, text, actionNode?) loadingBox(text?)   errorBox(error, onRetry)
// verdictBadge({verdict, icon})        reasonText({reason_key, reason_values})
// progressBar(ratio, label)            priceLabelText({kind, at})   staleNote(days)
// fieldError(text)                     formField({id, label, type, value, required, hint, error, options})
//                                        -> {node, input}   (options = [{value, label}] makes a <select>;
//                                           type "textarea" makes a <textarea>)
// receiptBadge(record) -> chip or null    receiptPanel(record, onChange, {maxMb}) -> div.receipt-panel
// confirmDialog(message, confirmLabel) -> Promise<boolean>
import { el, svgEl } from "/dom.js";
import { t, formatSize } from "/i18n.js";
import { apiUpload, apiDelete } from "/api.js";

// logo(size) -> inline Vivi logo (outline follows currentColor, check mark is purple)
export function logo(size = 38) {
  return svgEl("svg", {
    class: "brand-logo", viewBox: "0 0 64 64", width: size, height: size,
    role: "img", "aria-label": t("logo_label"),
  },
    svgEl("path", { d: "M22 18v-4a10 10 0 0 1 20 0v4", fill: "none", stroke: "currentColor",
      "stroke-width": "4", "stroke-linecap": "round" }),
    svgEl("rect", { x: "8", y: "18", width: "48", height: "38", rx: "10", fill: "none",
      stroke: "currentColor", "stroke-width": "4" }),
    svgEl("path", { d: "M23 31l9 14 9-14", fill: "none", stroke: "#7C5CFF", "stroke-width": "5",
      "stroke-linecap": "round", "stroke-linejoin": "round" }));
}

export function button(label, opts = {}) {
  const { onClick, variant = "secondary", type = "button", ariaLabel, disabled = false } = opts;
  const attrs = { type };
  if (ariaLabel) attrs["aria-label"] = ariaLabel;
  if (disabled) attrs.disabled = true;
  return el("button", {
    class: "btn btn-" + variant,
    text: label,
    attrs,
    on: onClick ? { click: onClick } : {},
  });
}

export function card(...children) {
  return el("section", { class: "card" }, ...children);
}

export function sectionTitle(text) {
  return el("h2", { class: "section-title", text });
}

export function emptyState(title, text, actionNode) {
  return el("div", { class: "empty-state card" },
    el("h2", { class: "empty-title", text: title }),
    text ? el("p", { class: "muted", text }) : null,
    actionNode || null);
}

export function loadingBox(text) {
  return el("div", { class: "loading-box", attrs: { role: "status" } },
    el("span", { class: "spinner", attrs: { "aria-hidden": "true" } }),
    el("span", { text: text || t("loading") }));
}

export function errorBox(error, onRetry) {
  const message = error && error.message ? error.message : String(error || "");
  return el("div", { class: "error-box", attrs: { role: "alert" } },
    el("p", { class: "error-text", text: message }),
    onRetry ? button(t("btn_try_again"), { onClick: onRetry, variant: "secondary" }) : null);
}

export function verdictBadge(info) {
  const verdict = (info && info.verdict) || "not_researched";
  const icon = (info && info.icon) || t("verdict_icon_" + verdict);
  return el("span", { class: "verdict verdict-" + verdict },
    el("span", { class: "verdict-icon", text: icon, attrs: { "aria-hidden": "true" } }),
    el("span", { class: "verdict-word", text: t("verdict_" + verdict) }));
}

export function reasonText(info) {
  if (!info || !info.reason_key) return el("span", { class: "reason muted" });
  return el("span", { class: "reason muted", text: t(info.reason_key, info.reason_values || {}) });
}

export function progressBar(ratio, label) {
  const r = Math.max(0, Math.min(1, Number(ratio) || 0));
  const percent = Math.round(r * 100);
  const bar = el("div", {
    class: "progress",
    attrs: { role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100",
      "aria-valuenow": String(percent), "aria-label": label || "" },
  }, el("div", { class: "progress-fill" }));
  bar.firstChild.style.width = percent + "%";
  return bar;
}

export function priceLabelText(label) {
  if (label && label.kind === "checked") return t("price_checked_at", { at: label.at });
  return t("price_not_confirmed");
}

export function staleNote(days) {
  return el("p", { class: "stale-note", text: t("stale_note", { days }) });
}

export function fieldError(text) {
  return el("p", { class: "field-error", text });
}

let fieldCounter = 0;

export function formField(opts) {
  const { id = "field-" + (++fieldCounter), label, type = "text", value = "",
    required = false, hint, error, options } = opts;
  const hintId = id + "-hint";
  const errorId = id + "-error";
  let input;
  const attrs = { id };
  if (required) attrs.required = true;
  const describedBy = [];
  if (hint) describedBy.push(hintId);
  if (error) describedBy.push(errorId);
  if (describedBy.length) attrs["aria-describedby"] = describedBy.join(" ");
  if (error) attrs["aria-invalid"] = "true";

  if (options) {
    input = el("select", { class: "input", attrs },
      options.map((o) => {
        const option = el("option", { text: o.label, attrs: { value: o.value } });
        if (String(o.value) === String(value)) option.selected = true;
        return option;
      }));
  } else if (type === "textarea") {
    input = el("textarea", { class: "input", attrs: { ...attrs, rows: "4" } });
    input.value = value ?? "";
  } else {
    input = el("input", { class: "input", attrs: { ...attrs, type } });
    input.value = value ?? "";
  }

  const node = el("div", { class: "form-field" },
    el("label", { text: label, attrs: { for: id } }),
    hint ? el("p", { class: "hint muted", text: hint, attrs: { id: hintId } }) : null,
    input,
    error ? el("p", { class: "field-error", text: error, attrs: { id: errorId } }) : null);
  return { node, input };
}

// ---- Receipts ----

const RECEIPT_TYPES = {
  "application/pdf": "PDF",
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WebP",
};

// Small chip: green when the file is saved, amber when it is missing. null = no receipt.
export function receiptBadge(record) {
  const receipt = record && record.receipt;
  if (!receipt) return null;
  if (receipt.available) {
    return el("span", { class: "chip chip-green", text: "✓ " + t("receipt_saved") });
  }
  return el("span", { class: "chip chip-amber", text: "! " + t("receipt_missing_badge") });
}

let receiptCounter = 0;

// The receipt box for one purchase. onChange(newRecord) is called after upload or delete.
export function receiptPanel(record, onChange, options = {}) {
  const maxMb = options.maxMb || 10;
  const receipt = record && record.receipt;
  const base = "/api/purchases/" + encodeURIComponent(record.id) + "/receipt";
  const panel = el("div", {
    class: "receipt-panel",
    attrs: { role: "group", "aria-label": t("receipt_panel_label") },
  });
  const controls = []; // everything we disable while an upload runs
  const message = el("div", { class: "receipt-message" });
  let busy = false;

  const setBusy = (value) => {
    busy = value;
    controls.forEach((c) => {
      if (value) c.setAttribute("disabled", "");
      else c.removeAttribute("disabled");
    });
  };

  // One hidden file input shared by all picker buttons in this panel.
  // A button calls input.click(): works with Tab + Enter/Space and screen readers.
  const input = el("input", {
    class: "receipt-input",
    attrs: {
      type: "file", id: "receipt-file-" + (++receiptCounter), hidden: true, tabindex: "-1",
      accept: "application/pdf,image/jpeg,image/png,image/webp",
    },
  });

  const showError = (text) => {
    message.replaceChildren(
      fieldError(text),
      button(t("btn_try_again"), { variant: "secondary", onClick: () => { if (!busy) input.click(); } }));
  };

  input.addEventListener("change", async () => {
    const file = input.files && input.files[0];
    input.value = ""; // so choosing the same file again still fires "change"
    if (!file || busy) return;
    setBusy(true);
    message.replaceChildren(el("p", { class: "muted", text: t("receipt_uploading"), attrs: { role: "status" } }));
    try {
      const updated = await apiUpload(base, file);
      message.replaceChildren();
      setBusy(false);
      if (onChange) onChange(updated);
    } catch (e) {
      setBusy(false);
      showError(e && e.message ? e.message : String(e));
    }
  });

  const pickButton = (label) => {
    const b = button(label, { variant: "secondary", onClick: () => { if (!busy) input.click(); } });
    b.classList.add("receipt-pick");
    controls.push(b);
    return b;
  };

  panel.appendChild(input);

  if (!receipt) {
    panel.appendChild(el("div", { class: "receipt-actions" }, pickButton(t("btn_add_receipt"))));
    panel.appendChild(el("p", { class: "receipt-meta", text: t("receipt_hint", { mb: maxMb }) }));
  } else {
    const typeWord = RECEIPT_TYPES[receipt.content_type] || "";
    panel.appendChild(receiptBadge(record));
    panel.appendChild(el("p", {
      class: "receipt-meta",
      text: [receipt.original_name, typeWord, formatSize(receipt.size)].filter(Boolean).join(" · "),
    }));
    const actions = el("div", { class: "receipt-actions" });
    if (receipt.available) {
      actions.appendChild(el("a", {
        class: "btn btn-secondary", text: t("btn_view_receipt"),
        attrs: { href: base, target: "_blank", rel: "noopener noreferrer" },
      }));
      actions.appendChild(el("a", {
        class: "btn btn-secondary", text: t("btn_download_receipt"),
        attrs: { href: base + "?download=1", download: receipt.original_name || "receipt" },
      }));
      actions.appendChild(pickButton(t("btn_replace_receipt")));
      const del = button(t("btn_delete_receipt"), {
        variant: "danger",
        onClick: async () => {
          if (busy) return;
          if (!(await confirmDialog(t("confirm_delete_receipt"), t("btn_delete_receipt")))) return;
          setBusy(true);
          try {
            const updated = await apiDelete(base);
            setBusy(false);
            if (onChange) onChange(updated);
          } catch (e) {
            setBusy(false);
            message.replaceChildren(fieldError(e && e.message ? e.message : String(e)));
          }
        },
      });
      controls.push(del);
      actions.appendChild(del);
    } else {
      panel.appendChild(el("p", { class: "muted", text: t("receipt_missing_text") }));
      actions.appendChild(pickButton(t("btn_add_receipt_again")));
    }
    panel.appendChild(actions);
  }
  panel.appendChild(message);
  return panel;
}

export function confirmDialog(message, confirmLabel) {
  return new Promise((resolve) => {
    const dialog = el("dialog", { class: "dialog", attrs: { "aria-label": message } });
    let answer = false;
    const finish = (value) => () => {
      answer = value;
      dialog.close();
    };
    dialog.appendChild(el("p", { class: "dialog-text", text: message }));
    dialog.appendChild(el("div", { class: "dialog-actions" },
      button(t("btn_cancel"), { onClick: finish(false), variant: "secondary" }),
      button(confirmLabel || t("btn_confirm"), { onClick: finish(true), variant: "danger" })));
    // Esc closes a native dialog and counts as "cancel".
    dialog.addEventListener("close", () => {
      dialog.remove();
      resolve(answer);
    });
    document.body.appendChild(dialog);
    dialog.showModal();
  });
}
