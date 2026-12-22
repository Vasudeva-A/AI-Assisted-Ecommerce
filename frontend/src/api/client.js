import { ApiError, parseApiError } from "../utils/errors";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);
const SKIP_REFRESH_PATHS = new Set([
  "/auth/login/",
  "/auth/register/",
  "/auth/refresh/",
  "/auth/logout/",
  "/auth/verify-email/",
  "/auth/resend-verification/",
  "/auth/password/forgot/",
  "/auth/password/reset/",
]);

let refreshPromise = null;

function readCookie(name) {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

async function ensureCsrfToken() {
  let token = readCookie("csrftoken");
  if (token) {
    return token;
  }
  const response = await fetch(`${API_BASE}/auth/csrf/`, {
    method: "GET",
    credentials: "include",
  });
  if (response.ok) {
    const data = await response.json();
    token = data.csrfToken || readCookie("csrftoken");
  }
  return token;
}

async function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const csrfToken = await ensureCsrfToken();
      const response = await fetch(`${API_BASE}/auth/refresh/`, {
        method: "POST",
        credentials: "include",
        headers: csrfToken ? { "X-CSRFToken": csrfToken } : {},
      });
      return response.ok;
    })().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

export async function apiRequest(path, options = {}, retried = false) {
  const method = (options.method || "GET").toUpperCase();
  const isFormData = options.body instanceof FormData;
  const headers = { ...(options.headers || {}) };

  if (!isFormData && options.body !== undefined && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  if (!SAFE_METHODS.has(method)) {
    const csrfToken = await ensureCsrfToken();
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
    }
  }

  const fetchOptions = {
    method,
    credentials: "include",
    headers,
  };

  if (options.body !== undefined) {
    fetchOptions.body = isFormData ? options.body : JSON.stringify(options.body);
  }

  const response = await fetch(`${API_BASE}${path}`, fetchOptions);

  if (response.status === 401 && !retried && !SKIP_REFRESH_PATHS.has(path)) {
    const refreshed = await refreshSession();
    if (refreshed) {
      return apiRequest(path, options, true);
    }
  }

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : null;

  if (!response.ok) {
    if (payload) {
      throw parseApiError(payload, response.status);
    }
    throw new ApiError("Request failed. Please try again.", response.status);
  }

  return payload;
}

export function getGoogleOAuthUrl() {
  return `${API_BASE}/auth/google/`;
}
