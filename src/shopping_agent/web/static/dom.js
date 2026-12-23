// dom.js - safe helpers for building page elements.
// RULE: all text is set with textContent / text nodes. Never put data into HTML strings.
// Usage: el("div", {class: "card", text: "Hi", attrs: {id: "x"}, on: {click: fn}}, child1, "text", [more])

// Only these link targets are allowed in href/src attributes.
const OK_URL = /^(#|\/|https?:\/\/)/i;

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  const p = props || {};
  if (p.class) node.className = p.class;
  if (p.text !== undefined && p.text !== null) node.textContent = String(p.text);
  if (p.attrs) {
    for (const [name, value] of Object.entries(p.attrs)) {
      const lower = name.toLowerCase();
      if (lower.startsWith("on") || lower === "inner" + "html") continue; // never allowed
      if (value === null || value === undefined || value === false) continue;
      if ((lower === "href" || lower === "src") && !OK_URL.test(String(value))) continue;
      node.setAttribute(name, value === true ? "" : String(value));
    }
  }
  if (p.on) {
    for (const [type, handler] of Object.entries(p.on)) node.addEventListener(type, handler);
  }
  if (p.dataset) {
    for (const [key, value] of Object.entries(p.dataset)) node.dataset[key] = String(value);
  }
  appendChildren(node, children);
  return node;
}

const SVG_NS = "http://www.w3.org/2000/svg";

// Builds an SVG element. Attribute names starting with "on" are rejected.
export function svgEl(tag, attrs = {}, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (name.toLowerCase().startsWith("on")) continue;
    if (value === null || value === undefined || value === false) continue;
    node.setAttribute(name, String(value));
  }
  appendChildren(node, children);
  return node;
}

function appendChildren(node, children) {
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    if (Array.isArray(child)) appendChildren(node, child);
    else if (child instanceof Node) node.appendChild(child);
    else node.appendChild(document.createTextNode(String(child)));
  }
}

export function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

// Returns the url only when it is http(s); otherwise null.
export function safeUrl(url) {
  if (typeof url !== "string") return null;
  const trimmed = url.trim();
  return /^https?:\/\//i.test(trimmed) ? trimmed : null;
}

// A link that opens in a new tab. Unsafe urls become a plain span.
export function externalLink(url, text, className) {
  const safe = safeUrl(url);
  if (!safe) return el("span", { class: className, text });
  return el("a", {
    class: className,
    text,
    attrs: { href: safe, target: "_blank", rel: "noopener noreferrer" },
  });
}
