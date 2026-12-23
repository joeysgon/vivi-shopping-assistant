// api.js - talk to the server with JSON.
// apiGet/apiPost/apiPut/apiDelete return parsed JSON, or throw ApiError.
// ApiError has: code, status, fields (per-field messages, e.g. {budget: "..."}), message.
import { t } from "/i18n.js";

export class ApiError extends Error {
  constructor(message, code = "error", status = 0, fields = {}) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.fields = fields || {};
  }
}

async function request(method, path, body) {
  const options = { method, headers: { Accept: "application/json" } };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  return send(path, options);
}

// Sends the request and returns parsed JSON, or throws ApiError.
async function send(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (e) {
    throw new ApiError(t("error_network"), "network", 0, {});
  }
  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch (e) {
      data = null;
    }
  }
  if (!response.ok) {
    const err = data && data.error ? data.error : {};
    throw new ApiError(
      err.message || t("error_generic", { reason: String(response.status) }),
      err.code || "http_" + response.status,
      response.status,
      err.fields || {},
    );
  }
  return data;
}

// Upload a File as the raw request body (used for receipts).
export async function apiUpload(path, file) {
  return send(path, {
    method: "PUT",
    headers: {
      Accept: "application/json",
      "Content-Type": file.type || "application/octet-stream",
      "X-Receipt-Filename": encodeURIComponent(file.name || ""),
    },
    body: file,
  });
}

export const apiGet = (path) => request("GET", path);
export const apiPost = (path, body) => request("POST", path, body === undefined ? {} : body);
export const apiPut = (path, body) => request("PUT", path, body === undefined ? {} : body);
export const apiDelete = (path) => request("DELETE", path);
