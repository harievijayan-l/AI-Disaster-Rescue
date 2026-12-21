import { apiRequest } from "./apiClient";

export function predictEmergencyPriority(payload) {
  return apiRequest("/api/priority/predict", {
    method: "POST",
    body: payload,
  });
}

export function fetchPrioritizedRequests(filters = {}) {
  const params = new URLSearchParams();
  if (filters.category && filters.category !== "ALL") {
    params.set("category", filters.category);
  }
  if (filters.status && filters.status !== "ALL") {
    params.set("status", filters.status);
  }
  if (filters.q && filters.q.trim()) {
    params.set("q", filters.q.trim());
  }
  if (filters.usedFallback === true) {
    params.set("used_fallback", "true");
  }
  if (filters.isOverride === true) {
    params.set("is_override", "true");
  }
  const query = params.toString();
  return apiRequest(`/api/priority/requests${query ? `?${query}` : ""}`);
}

export function fetchPriorityDetail(sosId) {
  return apiRequest(`/api/priority/${sosId}`);
}

export function overrideSosPriority(sosId, { priority_category, priority_score, reason }) {
  const body = { priority_category, reason };
  if (priority_score !== "" && priority_score !== null && priority_score !== undefined) {
    body.priority_score = Number(priority_score);
  }
  return apiRequest(`/api/priority/${sosId}/override`, {
    method: "PATCH",
    body,
  });
}

export function fetchPriorityBenchmark() {
  return apiRequest("/api/priority/benchmark");
}
