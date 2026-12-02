/**
 * Reusable Fetch API client with automatic CSRF header and standardized error handling.
 */
import { showToast } from "./toast.js";

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") : "";
}

export async function apiRequest(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      headers.set("X-CSRFToken", csrfToken);
    }
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
  }

  const response = await fetch(url, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
  });

  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  }

  if (!response.ok || (payload && payload.success === false)) {
    const errMsg =
      payload?.error?.message || `Request failed with status ${response.status}`;
    if (!options.silent) {
      showToast(errMsg, "error", "Error");
    }
    const err = new Error(errMsg);
    err.status = response.status;
    err.details = payload?.error?.details || null;
    throw err;
  }

  return payload;
}
