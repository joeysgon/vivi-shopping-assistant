// add.js - the Add product screen (#/add), a 3-step flow.
// Step 1: name + link. Step 2: budget + requirements. Step 3: priority + timeline.
// The typed values live in `state` (module level) so they survive a language
// switch (which calls render again) and moving back and forth between steps.
import { el, clear } from "/dom.js";
import { apiGet, apiPost, ApiError } from "/api.js";
import { t, priorityWord, timelineWord } from "/i18n.js";
import { button, card, formField, errorBox } from "/components.js";

const TOTAL_STEPS = 3;
// Which step holds which field (used to jump to the first invalid field).
const FIELD_STEP = { name: 1, link: 1, budget: 2, requirements: 2, priority: 3, timeline: 3 };
const PRIORITIES = ["Low", "Medium", "High"];
// Stored values (same as the server). Shown with timelineWord().
const TIMELINES = ["no rush", "within 6 months", "within 3 months", "ASAP"];

function freshState() {
  return {
    step: 1, name: "", link: "", budget: "", requirements: "",
    priority: "Medium", timeline: "no rush",
    errors: {},      // {field: message} from the server
    saved: null,     // {id, name} after a successful save
    busyNote: null,  // {text, itemId} when research is already running
    failure: null,   // an unexpected error to show
    saving: false,
  };
}

let state = freshState();

function go(hash) {
  window.location.hash = hash;
}

function stepIndicator() {
  return el("p", { class: "step-indicator muted", attrs: { role: "status" },
    text: t("add_step_indicator", { step: state.step, total: TOTAL_STEPS }) });
}

// Builds the fields of the current step. Returns {nodes, read} where read()
// copies the typed values into `state`.
function buildStep(rerender) {
  const err = state.errors;
  const fields = {};
  const nodes = [];
  const add = (key, opts) => {
    const f = formField({ ...opts, id: "add-" + key, error: err[key] });
    fields[key] = f.input;
    nodes.push(f.node);
    return f;
  };

  if (state.step === 1) {
    nodes.push(el("h2", { text: t("add_step1_title") }));
    add("name", { label: t("field_name"), value: state.name, required: true });
    add("link", { label: t("field_link"), type: "url", value: state.link,
      hint: t("optional") });
  } else if (state.step === 2) {
    nodes.push(el("h2", { text: t("add_step2_title") }));
    const budget = add("budget", { label: t("field_budget"), value: state.budget, required: true });
    budget.input.setAttribute("inputmode", "decimal");
    budget.input.classList.add("input-large");
    budget.input.style.fontSize = "1.5rem";
    add("requirements", { label: t("field_requirements"), type: "textarea",
      value: state.requirements, hint: t("optional") });
  } else {
    nodes.push(el("h2", { text: t("add_step3_title") }));
    add("priority", { label: t("field_priority") + " (" + t("optional") + ")",
      value: state.priority,
      options: PRIORITIES.map((v) => ({ value: v, label: priorityWord(v) })) });
    add("timeline", { label: t("field_timeline") + " (" + t("optional") + ")",
      value: state.timeline,
      options: TIMELINES.map((v) => ({ value: v, label: timelineWord(v) })) });
  }

  const read = () => {
    for (const [key, input] of Object.entries(fields)) state[key] = input.value;
  };
  return { nodes, read };
}

// Send the item to the server. 422 -> show errors and jump to the first bad step.
async function submit(rerender) {
  state.saving = true;
  state.failure = null;
  try {
    const item = await apiPost("/api/wishlist", {
      name: state.name, link: state.link, budget: state.budget,
      requirements: state.requirements, priority: state.priority, timeline: state.timeline,
    });
    const saved = { id: item.id, name: item.name };
    state = freshState(); // success: clear the typed values
    state.saved = saved;
  } catch (error) {
    state.saving = false;
    if (error instanceof ApiError && error.status === 422 && error.fields) {
      state.errors = error.fields;
      const steps = Object.keys(error.fields).map((k) => FIELD_STEP[k]).filter(Boolean);
      if (steps.length) state.step = Math.min(...steps);
    } else {
      state.failure = error;
    }
  }
  rerender();
}

// "Research now": start research, or explain that another one is running.
async function startResearch(rerender) {
  const id = state.saved.id;
  state.busyNote = null;
  state.failure = null;
  try {
    await apiPost("/api/wishlist/" + encodeURIComponent(id) + "/research");
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      let runningId = null;
      try {
        runningId = (await apiGet("/api/research/status")).item_id;
      } catch (e) {
        runningId = null; // no link then, the message is still shown
      }
      state.busyNote = { text: error.message || t("research_busy"), itemId: runningId };
    } else {
      state.failure = error;
    }
    rerender();
    return;
  }
  window.dispatchEvent(new CustomEvent("research-started"));
  state = freshState();
  go("#/item/" + encodeURIComponent(id));
}

function successCard(rerender) {
  const children = [
    el("h2", { text: t("add_saved", { name: state.saved.name }) }),
    el("p", { text: t("add_offer_research") }),
  ];
  if (state.busyNote) {
    children.push(el("p", { class: "error-text", attrs: { role: "alert" }, text: state.busyNote.text }));
    if (state.busyNote.itemId) {
      children.push(el("a", { class: "btn btn-secondary", text: t("add_see_running"),
        attrs: { href: "#/item/" + encodeURIComponent(state.busyNote.itemId) } }));
    }
  }
  if (state.failure) children.push(errorBox(state.failure));
  children.push(el("div", { class: "actions" },
    button(t("btn_research_now"), { variant: "primary", onClick: () => startResearch(rerender) }),
    button(t("add_later"), { onClick: () => { state = freshState(); go("#/home"); } })));
  return card(...children);
}

export async function render(container, params) {
  const rerender = () => render(container, params);
  clear(container);
  container.appendChild(el("h1", { text: t("add_title") }));

  if (state.saved) {
    container.appendChild(successCard(rerender));
    return;
  }

  const { nodes, read } = buildStep(rerender);
  const isLast = state.step === TOTAL_STEPS;
  const form = el("form", { class: "add-form", attrs: { novalidate: true },
    on: { submit: (event) => {
      event.preventDefault();
      read();
      if (isLast) submit(rerender);
      else { state.step += 1; state.errors = {}; rerender(); }
    } } });

  form.appendChild(stepIndicator());
  if (Object.keys(state.errors).length) {
    form.appendChild(el("p", { class: "field-error", attrs: { role: "alert" },
      text: t("error_fix_fields") }));
  }
  if (state.failure) form.appendChild(errorBox(state.failure));
  nodes.forEach((n) => form.appendChild(n));

  const actions = el("div", { class: "actions" });
  if (state.step > 1) {
    actions.appendChild(button(t("btn_back"), { onClick: () => {
      read(); state.step -= 1; state.errors = {}; rerender();
    } }));
  }
  actions.appendChild(button(isLast ? t("btn_save") : t("btn_next"),
    { variant: "primary", type: "submit", disabled: state.saving }));
  actions.appendChild(button(t("btn_cancel"), { onClick: () => { state = freshState(); go("#/home"); } }));
  form.appendChild(actions);
  container.appendChild(form);
}
