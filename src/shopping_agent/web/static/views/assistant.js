// assistant.js - the Assistant (chat) screen at #/assistant[?item=<id>].
// All text (ours, the user's and the model's) is shown with textContent via el().
// The assistant never starts research by itself: only the "Research now" button does.
import { el, clear } from "/dom.js";
import { apiGet, apiPost } from "/api.js";
import { t } from "/i18n.js";
import { button } from "/components.js";

// Kept at module level so a language switch or leaving the screen keeps the chat.
const state = {
  messages: [], // {role: "user"|"assistant", content, error?, question?, suggest?, note?}
  context: null, // null = whole wishlist, otherwise a wishlist item id
  pending: false,
  draft: "",
  aboutApplied: "", // the "item|about" pair already put into the input (so it is filled only once)
};

// The currently shown screen (null when we left it). Lets a late answer redraw the log.
let current = null;

const HISTORY_LIMIT = 10;

// ---- small helpers -------------------------------------------------------

// Split text on line breaks into separate paragraphs (no HTML involved).
function paragraphs(text) {
  return String(text ?? "").split("\n").map((line) => el("p", { class: "msg-line", text: line }));
}

// ---- talking to the server ----------------------------------------------

async function sendQuestion(question, isRetry) {
  if (state.pending) return;
  if (!isRetry) state.messages.push({ role: "user", content: question });
  state.pending = true;
  redraw();

  // The last 10 real messages before this question (error bubbles are not part of the talk).
  const history = state.messages
    .filter((m) => !m.error)
    .slice(0, -1)
    .slice(-HISTORY_LIMIT)
    .map((m) => ({ role: m.role, content: String(m.content).slice(0, 4000) }));

  try {
    const data = await apiPost("/api/chat", {
      question,
      history,
      item_id: state.context,
    });
    const message = { role: "assistant", content: data.answer };
    if (data.suggest_research_item_id) {
      message.suggest = {
        id: data.suggest_research_item_id,
        name: data.suggest_research_item_name || "",
      };
    }
    state.messages.push(message);
  } catch (error) {
    state.messages.push({
      role: "assistant",
      error: true,
      content: error && error.message ? error.message : t("error_generic", { reason: "" }),
      question,
    });
  }
  state.pending = false;
  redraw();
}

// Only called from the "Research now" button's click handler.
async function startResearch(message) {
  try {
    await apiPost("/api/wishlist/" + encodeURIComponent(message.suggest.id) + "/research");
    window.dispatchEvent(new CustomEvent("research-started"));
    location.hash = "#/item/" + encodeURIComponent(message.suggest.id);
  } catch (error) {
    // 409 means another research is running; other errors show the server message too.
    message.note = error && error.status === 409 ? t("research_busy") : error.message;
    redraw();
  }
}

function redraw() {
  if (current) current.drawLog();
}

// ---- the screen ----------------------------------------------------------

export async function render(container, params) {
  const query = params && params.query ? params.query : new URLSearchParams();
  const wanted = query.get("item");
  if (wanted) state.context = wanted;

  // Item list for the context chips. If it fails the chat still works for "All wishlist".
  let items = [];
  try {
    const data = await apiGet("/api/wishlist");
    items = (data && data.items) || [];
  } catch (error) {
    items = [];
  }
  if (state.context && !items.some((i) => i.id === state.context)) state.context = null;

  clear(container);
  container.appendChild(el("link", { attrs: { rel: "stylesheet", href: "/views/assistant.css" } }));

  const root = el("div", { class: "assistant" });
  container.appendChild(root);

  // Header with title and "New chat".
  const newChat = button(t("assistant_new_chat"), {
    variant: "secondary",
    onClick: () => {
      if (state.pending) return;
      state.messages = [];
      drawLog();
      input.focus();
    },
  });
  root.appendChild(el("div", { class: "assistant-head" },
    el("h1", { class: "assistant-title", text: t("chat_title") }), newChat));

  // Context chips.
  const chipBox = el("div", { class: "assistant-chips", attrs: { role: "group", "aria-label": t("chat_context_label") } });
  const knows = el("p", { class: "muted assistant-knows" });
  root.appendChild(el("p", { class: "muted", text: t("assistant_context_help") }));
  root.appendChild(chipBox);
  root.appendChild(knows);

  function drawChips() {
    clear(chipBox);
    const choices = [{ id: null, label: t("chat_context_all") }]
      .concat(items.map((i) => ({ id: i.id, label: t("chat_context_item", { name: i.name }) })));
    for (const choice of choices) {
      const selected = state.context === choice.id;
      chipBox.appendChild(el("button", {
        class: "chip assistant-chip" + (selected ? " is-selected" : ""),
        text: choice.label,
        attrs: { type: "button", "aria-pressed": selected ? "true" : "false" },
        on: {
          click: () => {
            state.context = choice.id;
            drawChips();
            drawLog();
          },
        },
      }));
    }
    knows.textContent = state.context ? t("assistant_knows_item") : t("assistant_knows_all");
  }

  // Message list.
  const log = el("div", {
    class: "assistant-log",
    attrs: { role: "log", "aria-live": "polite", "aria-label": t("assistant_log_label") },
  });
  const suggestionBox = el("div", { class: "assistant-suggestions" });
  root.appendChild(log);
  root.appendChild(suggestionBox);

  // Input row.
  const input = el("textarea", {
    class: "input assistant-input",
    attrs: {
      id: "assistant-input",
      rows: "2",
      maxlength: "2000",
      placeholder: state.context ? t("chat_placeholder_item") : t("chat_placeholder"),
    },
  });
  input.value = state.draft;
  const sendButton = button(t("btn_send"), { variant: "primary", type: "submit" });
  sendButton.classList.add("assistant-send");
  const form = el("form", { class: "assistant-form" },
    el("label", { class: "visually-hidden", text: t("assistant_input_label"), attrs: { for: "assistant-input" } }),
    input, sendButton);
  root.appendChild(form);

  function submit(text) {
    const question = String(text).trim();
    if (!question || state.pending) return;
    state.draft = "";
    input.value = "";
    sendQuestion(question, false);
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submit(input.value);
  });
  input.addEventListener("input", () => {
    state.draft = input.value;
  });
  input.addEventListener("keydown", (event) => {
    // Enter sends, Shift+Enter makes a new line.
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      submit(input.value);
    }
  });

  function bubble(message) {
    const isUser = message.role === "user";
    const kind = isUser ? "user" : message.error ? "error" : "bot";
    const node = el("div", { class: "msg msg-" + kind },
      el("p", { class: "msg-who", text: isUser ? t("assistant_you") : t("assistant_assistant") }),
      paragraphs(message.content));
    if (message.error) {
      node.setAttribute("role", "alert");
      // Only the newest error can be retried.
      if (state.messages[state.messages.length - 1] === message)
      node.appendChild(button(t("btn_try_again"), {
        variant: "secondary",
        disabled: state.pending,
        onClick: () => {
          // Remove this error bubble and ask the same question again.
          const index = state.messages.indexOf(message);
          if (index >= 0) state.messages.splice(index, 1);
          sendQuestion(message.question, true);
        },
      }));
    }
    if (message.suggest) {
      node.appendChild(el("p", { class: "muted", text: t("chat_suggest_research", { name: message.suggest.name }) }));
      node.appendChild(button(t("assistant_research_now", { name: message.suggest.name }), {
        variant: "primary",
        onClick: () => startResearch(message),
      }));
      if (message.note) node.appendChild(el("p", { class: "field-error", text: message.note, attrs: { role: "alert" } }));
    }
    return node;
  }

  function drawLog() {
    clear(log);
    if (state.messages.length === 0 && !state.pending) {
      log.appendChild(el("div", { class: "assistant-empty" },
        el("h2", { class: "empty-title", text: t("assistant_empty_title") }),
        el("p", { class: "muted", text: t("assistant_empty_text") })));
    }
    for (const message of state.messages) log.appendChild(bubble(message));
    if (state.pending) {
      log.appendChild(el("div", { class: "msg msg-bot msg-thinking", attrs: { role: "status" } },
        el("p", { class: "msg-line", text: t("chat_thinking") })));
    }
    log.scrollTop = log.scrollHeight;

    // Suggested questions for the current context.
    clear(suggestionBox);
    const prefix = state.context ? "chat_suggestions_item_" : "chat_suggestions_all_";
    suggestionBox.appendChild(el("p", { class: "muted assistant-suggest-title", text: t("assistant_suggestions") }));
    for (const n of [1, 2, 3]) {
      const question = t(prefix + n);
      suggestionBox.appendChild(button(question, {
        variant: "secondary",
        disabled: state.pending,
        onClick: () => submit(question),
      }));
    }
    sendButton.disabled = state.pending;
    input.placeholder = state.context ? t("chat_placeholder_item") : t("chat_placeholder");
  }

  drawChips();
  drawLog();
  current = { drawLog };

  // "Ask the assistant about this": put the text in the input and focus it.
  // It is only filled in, never sent. It is filled once per item+about pair,
  // and only when the draft is empty (so a language switch or a cleared box stays as is).
  const about = (query.get("about") || "").trim();
  if (about) {
    const key = (wanted || "") + "|" + about;
    if (state.aboutApplied !== key) {
      state.aboutApplied = key;
      if (!state.draft.trim()) {
        state.draft = about + ": ";
        input.value = state.draft;
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
      }
    }
  }

  // Cleanup: the screen is going away; a late answer is still stored in `state`.
  return () => {
    current = null;
  };
}
