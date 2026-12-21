import { env } from "../config/env";
import { apiRequest } from "./apiClient";

function buildQuery(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== "" && value !== "ALL") {
      sp.set(key, String(value).trim());
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export async function fetchAnalyticsSummary(filters = {}) {
  return apiRequest(`/api/v1/analytics/summary${buildQuery(filters)}`);
}

export function buildAnalyticsCsvUrl(filters = {}) {
  return `${env.apiBaseUrl}/api/v1/analytics/export.csv${buildQuery(filters)}`;
}
