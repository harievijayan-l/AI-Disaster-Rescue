import { env } from "../config/env";

const REQUEST_TIMEOUT_MS = 8000;
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const NO_REFRESH_PATHS = new Set([
  "/api/auth/login",
  "/api/auth/register",
  "/api/auth/refresh",
  "/api/v1/auth/login",
  "/api/v1/auth/register",
  "/api/v1/auth/refresh",
]);

let inMemoryCsrfToken = null;
let sessionExpiredHandler = null;
let activeRefreshPromise = null;

export class ApiError extends Error {
  constructor(message, status = 0, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || null;
}

export function clearCsrfToken() {
  inMemoryCsrfToken = null;
}

export function setSessionExpiredHandler(handler) {
  sessionExpiredHandler = typeof handler === "function" ? handler : null;
}

export function readCsrfCookie() {
  if (typeof document === "undefined" || !document.cookie) {
    return inMemoryCsrfToken;
  }
  const cookies = document.cookie.split(";");
  for (const part of cookies) {
    const [rawKey, ...rest] = part.trim().split("=");
    if (rawKey === "csrf_token") {
      return decodeURIComponent(rest.join("=")) || inMemoryCsrfToken;
    }
  }
  return inMemoryCsrfToken;
}

function formatErrorDetail(payload, fallbackStatus) {
  if (!payload) return `Request failed with HTTP ${fallbackStatus}`;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    return payload.detail
      .map((item) => item?.msg || item?.message || JSON.stringify(item))
      .join("; ");
  }
  return `Request failed with HTTP ${fallbackStatus}`;
}

async function rawFetch(path, options = {}) {
  const { method = "GET", body, headers = {} } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const upperMethod = method.toUpperCase();
  const requestHeaders = {
    Accept: "application/json",
    ...headers,
  };

  if (body !== undefined) {
    requestHeaders["Content-Type"] = "application/json";
  }

  if (UNSAFE_METHODS.has(upperMethod)) {
    const csrfToken = readCsrfCookie();
    if (csrfToken) {
      requestHeaders["X-CSRF-Token"] = csrfToken;
    }
  }

  try {
    const response = await fetch(`${env.apiBaseUrl}${path}`, {
      method: upperMethod,
      credentials: "include",
      headers: requestHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    let payload = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      payload = await response.json();
    }

    if (!response.ok) {
      throw new ApiError(formatErrorDetail(payload, response.status), response.status, payload);
    }

    if (payload && typeof payload.csrf_token === "string" && payload.csrf_token) {
      setCsrfToken(payload.csrf_token);
    }

    return payload;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err?.name === "AbortError") {
      throw new ApiError("Request timed out while contacting the server.", 408);
    }
    throw new ApiError(err?.message || "Unable to reach backend server.", 0);
  } finally {
    clearTimeout(timer);
  }
}

async function performSingleFlightRefresh() {
  if (!activeRefreshPromise) {
    activeRefreshPromise = rawFetch("/api/auth/refresh", { method: "POST" }).finally(() => {
      activeRefreshPromise = null;
    });
  }
  return activeRefreshPromise;
}

export async function apiRequest(path, options = {}) {
  const { skipRefresh = false } = options;

  try {
    return await rawFetch(path, options);
  } catch (err) {
    const shouldAttemptRefresh =
      err instanceof ApiError &&
      err.status === 401 &&
      !skipRefresh &&
      !NO_REFRESH_PATHS.has(path);

    if (!shouldAttemptRefresh) {
      throw err;
    }

    try {
      await performSingleFlightRefresh();
    } catch (refreshErr) {
      clearCsrfToken();
      if (sessionExpiredHandler) {
        sessionExpiredHandler("Your session has expired or been revoked. Please sign in again.");
      }
      throw refreshErr;
    }

    return rawFetch(path, options);
  }
}

export async function fetchHealthStatus() {
  return apiRequest("/api/v1/health", { skipRefresh: true });
}
