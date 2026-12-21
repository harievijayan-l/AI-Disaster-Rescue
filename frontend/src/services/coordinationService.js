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

// --- GIS Map ---
export async function fetchGisMapData({ priority, category, status, q } = {}) {
  const qs = buildQuery({ priority, category, status, q });
  return apiRequest(`/api/v1/map/data${qs}`);
}

// --- Rescue Teams ---
export async function fetchRescueTeams({ status, specialization, mineOnly } = {}) {
  const qs = buildQuery({
    status,
    specialization,
    mine_only: mineOnly ? "true" : undefined,
  });
  return apiRequest(`/api/v1/rescue-teams${qs}`);
}

export async function fetchRescueTeamById(teamId) {
  return apiRequest(`/api/v1/rescue-teams/${teamId}`);
}

export async function fetchTeamLeaders() {
  return apiRequest("/api/v1/rescue-teams/leaders");
}

export async function createRescueTeam(payload) {
  return apiRequest("/api/v1/rescue-teams", {
    method: "POST",
    body: payload,
  });
}

export async function updateRescueTeam(teamId, payload) {
  return apiRequest(`/api/v1/rescue-teams/${teamId}`, {
    method: "PATCH",
    body: payload,
  });
}

export async function updateTeamLocation(teamId, { latitude, longitude }) {
  return apiRequest(`/api/v1/rescue-teams/${teamId}/location`, {
    method: "PATCH",
    body: { latitude: Number(latitude), longitude: Number(longitude) },
  });
}

export async function updateTeamAvailability(teamId, { status, reason }) {
  return apiRequest(`/api/v1/rescue-teams/${teamId}/availability`, {
    method: "PATCH",
    body: { status, reason: reason || undefined },
  });
}

export async function fetchTeamHistory(teamId) {
  return apiRequest(`/api/v1/rescue-teams/${teamId}/history`);
}

// --- Intelligent Recommendations & Assignments ---
export async function fetchTeamRecommendations(sosId) {
  return apiRequest(`/api/v1/assignments/recommendations/${sosId}`);
}

export async function fetchAssignments({ status, teamId, sosRequestId } = {}) {
  const qs = buildQuery({
    status,
    team_id: teamId,
    sos_request_id: sosRequestId,
  });
  return apiRequest(`/api/v1/assignments${qs}`);
}

export async function fetchAssignmentById(assignmentId) {
  return apiRequest(`/api/v1/assignments/${assignmentId}`);
}

export async function fetchAssignmentHistory(assignmentId) {
  return apiRequest(`/api/v1/assignments/${assignmentId}/history`);
}

export async function dispatchRescueTeam(payload) {
  return apiRequest("/api/v1/assignments", {
    method: "POST",
    body: payload,
  });
}

export async function acceptRescueAssignment(assignmentId) {
  return apiRequest(`/api/v1/assignments/${assignmentId}/accept`, {
    method: "POST",
  });
}

export async function updateAssignmentProgress(assignmentId, payload) {
  return apiRequest(`/api/v1/assignments/${assignmentId}/progress`, {
    method: "PATCH",
    body: payload,
  });
}

export async function completeRescueAssignment(assignmentId, payload) {
  return apiRequest(`/api/v1/assignments/${assignmentId}/complete`, {
    method: "POST",
    body: payload,
  });
}

export async function cancelRescueAssignment(assignmentId, reason) {
  return apiRequest(`/api/v1/assignments/${assignmentId}/cancel`, {
    method: "POST",
    body: { reason },
  });
}
