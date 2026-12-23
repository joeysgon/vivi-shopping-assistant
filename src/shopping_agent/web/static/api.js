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

export const apiGet = (path) => request("GET", path);
export const apiPost = (path, body) => request("POST", path, body === undefined ? {} : body);
export const apiPut = (path, body) => request("PUT", path, body === undefined ? {} : body);
export const apiDelete = (path) => request("DELETE", path);
