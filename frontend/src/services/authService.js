import { apiRequest, clearCsrfToken } from "./apiClient";

export function loginUser({ email, password }) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    body: { email, password },
    skipRefresh: true,
  });
}

export function registerUser({ full_name, email, password, role }) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: { full_name, email, password, role },
    skipRefresh: true,
  });
}

export function refreshSessionTokens() {
  return apiRequest("/api/auth/refresh", {
    method: "POST",
    skipRefresh: true,
  });
}

export async function logoutUser() {
  try {
    return await apiRequest("/api/auth/logout", {
      method: "POST",
      skipRefresh: true,
    });
  } finally {
    clearCsrfToken();
  }
}

export function fetchCurrentUser() {
  return apiRequest("/api/auth/me");
}

export function fetchAdminDashboard() {
  return apiRequest("/api/v1/dashboards/admin");
}

export function fetchOfficerDashboard() {
  return apiRequest("/api/v1/dashboards/officer");
}

export function fetchRescueDashboard() {
  return apiRequest("/api/v1/dashboards/rescue");
}

export function fetchCitizenDashboard() {
  return apiRequest("/api/v1/dashboards/citizen");
}

export function fetchAllUsers() {
  return apiRequest("/api/v1/users");
}

export function updateUserRole(userId, role) {
  return apiRequest(`/api/v1/users/${userId}/role`, {
    method: "PATCH",
    body: { role },
  });
}

export function updateUserStatus(userId, isActive) {
  return apiRequest(`/api/v1/users/${userId}/status`, {
    method: "PATCH",
    body: { is_active: isActive },
  });
}
