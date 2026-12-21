import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../routes/AppRoutes";
import { AuthProvider } from "../auth/AuthContext";
import { clearCsrfToken } from "../services/apiClient";

function jsonResponse(payload, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    })
  );
}

function renderAppAt(initialPath = "/login") {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Frontend Authentication, Session Security, RBAC Routes, and All 4 Dashboards", () => {
  beforeEach(() => {
    clearCsrfToken();
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("validates login inputs, shows loading state, handles 401 failures, and redirects by role", async () => {
    let resolveLogin;
    const pendingLoginPromise = new Promise((resolve) => {
      resolveLogin = resolve;
    });

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((url, options = {}) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({ detail: "Not authenticated" }, 401);
      }
      if (url.endsWith("/api/auth/refresh")) {
        return jsonResponse({ detail: "Refresh token cookie is missing" }, 401);
      }
      if (url.endsWith("/api/auth/login")) {
        const body = JSON.parse(options.body);
        if (body.password === "wrongpass") {
          return jsonResponse({ detail: "Invalid email or password" }, 401);
        }
        return pendingLoginPromise;
      }
      if (url.endsWith("/api/v1/dashboards/officer")) {
        return jsonResponse({
          user: {
            id: "u-off-1",
            full_name: "Officer Rao",
            email: "officer@agency.gov",
            role: "OFFICER",
            is_active: true,
            is_verified: true,
            token_version: 1,
            created_at: "2026-12-18T10:00:00Z",
          },
          permissions: ["disaster_reports:view_all", "disaster_reports:verify"],
          active_rescue_members: 4,
          active_citizens: 12,
          disaster_reports_count: 0,
          rescue_operations_count: 0,
        });
      }
      if (String(url).includes("/api/priority/requests")) {
        return jsonResponse([]);
      }
      return jsonResponse({ detail: "Unhandled" }, 404);
    });

    renderAppAt("/login");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/valid email/i);

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "officer@agency.gov" },
    });
    fireEvent.change(screen.getByLabelText(/^Password$/i), {
      target: { value: "wrongpass" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password")
    );

    fireEvent.change(screen.getByLabelText(/^Password$/i), {
      target: { value: "OfficerPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(screen.getByRole("button", { name: /Signing in/i })).toBeDisabled();

    resolveLogin(
      new Response(
        JSON.stringify({
          user: {
            id: "u-off-1",
            full_name: "Officer Rao",
            email: "officer@agency.gov",
            role: "OFFICER",
            is_active: true,
            is_verified: true,
            token_version: 1,
            created_at: "2026-12-18T10:00:00Z",
          },
          permissions: ["disaster_reports:view_all", "disaster_reports:verify"],
          redirect_to: "/officer",
          csrf_token: "csrf-officer-token",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: "Disaster Management Officer Dashboard" })
      ).toBeInTheDocument()
    );
    await waitFor(() =>
      expect(screen.getByText("disaster_reports:view_all")).toBeInTheDocument()
    );
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/login",
      expect.objectContaining({ credentials: "include" })
    );
  });

  it("validates public registration, omits ADMIN/OFFICER options, and redirects to verified role", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({ detail: "Not authenticated" }, 401);
      }
      if (url.endsWith("/api/auth/refresh")) {
        return jsonResponse({ detail: "Refresh token cookie is missing" }, 401);
      }
      if (url.endsWith("/api/auth/register")) {
        return jsonResponse(
          {
            user: {
              id: "u-cit-1",
              full_name: "Maya Sharma",
              email: "maya@example.com",
              role: "CITIZEN",
              is_active: true,
              is_verified: false,
              token_version: 1,
              created_at: "2026-12-18T10:05:00Z",
            },
            permissions: ["disaster_reports:create", "disaster_reports:view_own"],
            redirect_to: "/citizen",
            csrf_token: "csrf-citizen-token",
          },
          201
        );
      }
      if (url.endsWith("/api/v1/dashboards/citizen")) {
        return jsonResponse({
          user: {
            id: "u-cit-1",
            full_name: "Maya Sharma",
            email: "maya@example.com",
            role: "CITIZEN",
            is_active: true,
            is_verified: false,
            token_version: 1,
            created_at: "2026-12-18T10:05:00Z",
          },
          permissions: ["disaster_reports:create", "disaster_reports:view_own"],
          own_reports_count: 0,
          own_requests_count: 0,
        });
      }
      return jsonResponse({ detail: "Unhandled" }, 404);
    });

    renderAppAt("/register");
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Create Account" })).toBeInTheDocument()
    );

    const roleSelect = screen.getByLabelText(/Account Role/i);
    const optionsText = within(roleSelect)
      .getAllByRole("option")
      .map((opt) => opt.value);
    expect(optionsText).toEqual(["CITIZEN", "RESCUE_MEMBER"]);

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: "Maya Sharma" } });
    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "maya@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/i), { target: { value: "StrongPass123!" } });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), {
      target: { value: "Mismatch123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/Passwords do not match/i);

    fireEvent.change(screen.getByLabelText(/Confirm Password/i), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));

    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Citizen Dashboard" })).toBeInTheDocument()
    );
    await waitFor(() =>
      expect(screen.getByText("disaster_reports:view_own")).toBeInTheDocument()
    );
  });

  it("rotates expired access token cleanly and redirects to login when refresh is rejected", async () => {
    let citizenCallCount = 0;
    let refreshAttempt = 0;

    const citizenUser = {
      id: "u-cit-rot",
      full_name: "Rotated Citizen",
      email: "rotated@example.com",
      role: "CITIZEN",
      is_active: true,
      is_verified: true,
      token_version: 1,
      created_at: "2026-12-18T10:05:00Z",
    };

    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({
          user: citizenUser,
          permissions: ["disaster_reports:view_own"],
          redirect_to: "/citizen",
          csrf_token: "csrf-initial",
        });
      }
      if (url.endsWith("/api/v1/dashboards/citizen")) {
        citizenCallCount += 1;
        if (citizenCallCount === 1) {
          return jsonResponse({ detail: "Token has expired" }, 401);
        }
        if (citizenCallCount === 2) {
          return jsonResponse({
            user: citizenUser,
            permissions: ["disaster_reports:view_own"],
            own_reports_count: 0,
            own_requests_count: 0,
          });
        }
        // Third call (user clicks Refresh after session revoked) -> 401
        return jsonResponse({ detail: "Token has been revoked" }, 401);
      }
      if (url.endsWith("/api/auth/refresh")) {
        refreshAttempt += 1;
        if (refreshAttempt === 1) {
          return jsonResponse({
            user: citizenUser,
            permissions: ["disaster_reports:view_own"],
            redirect_to: "/citizen",
            csrf_token: "csrf-rotated",
          });
        }
        return jsonResponse({ detail: "Refresh token reuse detected" }, 401);
      }
      return jsonResponse({ detail: "Unhandled" }, 404);
    });

    renderAppAt("/citizen");

    // 1) Initial 401 transparently rotated via POST /api/auth/refresh and rendered Citizen Dashboard
    await waitFor(() =>
      expect(screen.getByText("disaster_reports:view_own")).toBeInTheDocument()
    );
    expect(refreshAttempt).toBe(1);

    // 2) Next Refresh click hits revoked session (401 on refresh) -> redirects to /login with notice
    fireEvent.click(screen.getByRole("button", { name: /^Refresh$/i }));

    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument());
    expect(screen.getByRole("status")).toHaveTextContent(
      /session has expired or been revoked/i
    );
  });

  it("redirects unauthenticated users to login and blocks cross-role dashboard access", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url.endsWith("/api/auth/me") || url.endsWith("/api/auth/refresh")) {
        return jsonResponse({ detail: "Not authenticated" }, 401);
      }
      return jsonResponse({ detail: "Not authenticated" }, 401);
    });

    renderAppAt("/admin");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument());

    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({
          user: {
            id: "u-cit-2",
            full_name: "Citizen User",
            email: "citizen@example.com",
            role: "CITIZEN",
            is_active: true,
            is_verified: false,
            token_version: 1,
            created_at: "2026-12-18T10:05:00Z",
          },
          permissions: ["disaster_reports:view_own"],
          redirect_to: "/citizen",
          csrf_token: "csrf-cit-2",
        });
      }
      if (url.endsWith("/api/v1/dashboards/citizen")) {
        return jsonResponse({
          user: {
            id: "u-cit-2",
            full_name: "Citizen User",
            email: "citizen@example.com",
            role: "CITIZEN",
            is_active: true,
            is_verified: false,
            token_version: 1,
            created_at: "2026-12-18T10:05:00Z",
          },
          permissions: ["disaster_reports:view_own"],
          own_reports_count: 0,
          own_requests_count: 0,
        });
      }
      return jsonResponse({ detail: "Forbidden" }, 403);
    });

    renderAppAt("/admin");
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /403 · Unauthorized Access/i })).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole("link", { name: /Return to Authorized Dashboard/i }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Citizen Dashboard" })).toBeInTheDocument()
    );
  });

  it("renders Admin dashboard, sends CSRF header on role update, and signs out cleanly", async () => {
    const adminUser = {
      id: "u-admin",
      full_name: "Root Admin",
      email: "admin@agency.gov",
      role: "ADMIN",
      is_active: true,
      is_verified: true,
      token_version: 1,
      created_at: "2026-12-18T10:00:00Z",
    };
    const memberUser = {
      id: "u-cit",
      full_name: "Asha Citizen",
      email: "asha@example.com",
      role: "CITIZEN",
      is_active: true,
      is_verified: false,
      token_version: 1,
      created_at: "2026-12-18T10:10:00Z",
    };

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((url, options = {}) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({
          user: adminUser,
          permissions: ["users:manage", "users:assign_staff_roles", "system:manage"],
          redirect_to: "/admin",
          csrf_token: "csrf-admin-123",
        });
      }
      if (url.endsWith("/api/v1/dashboards/admin")) {
        return jsonResponse({
          user: adminUser,
          permissions: ["users:manage", "users:assign_staff_roles", "system:manage"],
          total_users: 2,
          active_users: 2,
          role_counts: { ADMIN: 1, OFFICER: 0, RESCUE_MEMBER: 0, CITIZEN: 1 },
        });
      }
      if (url.endsWith("/api/v1/users")) {
        return jsonResponse([adminUser, memberUser]);
      }
      if (url.endsWith(`/api/v1/users/${memberUser.id}/role`)) {
        expect(options.headers["X-CSRF-Token"]).toBe("csrf-admin-123");
        return jsonResponse({ ...memberUser, role: "OFFICER" });
      }
      if (url.endsWith("/api/auth/logout")) {
        expect(options.headers["X-CSRF-Token"]).toBe("csrf-admin-123");
        return jsonResponse({ detail: "Logged out successfully" });
      }
      return jsonResponse({ detail: "Unhandled" }, 404);
    });

    renderAppAt("/admin");

    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Admin Dashboard" })).toBeInTheDocument()
    );
    await waitFor(() => expect(screen.getByText("asha@example.com")).toBeInTheDocument());

    const roleDropdown = screen.getByLabelText("Assign role for asha@example.com");
    fireEvent.change(roleDropdown, { target: { value: "OFFICER" } });

    await waitFor(() => expect(roleDropdown).toHaveValue("OFFICER"));

    fireEvent.click(screen.getByRole("button", { name: /Sign Out/i }));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign In" })).toBeInTheDocument());
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/auth/logout",
      expect.objectContaining({ method: "POST", credentials: "include" })
    );
  });

  it("renders Rescue Team dashboard with backend mission permissions", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse({
          user: {
            id: "u-res",
            full_name: "Responder Alpha",
            email: "alpha@rescue.org",
            role: "RESCUE_MEMBER",
            is_active: true,
            is_verified: true,
            token_version: 1,
            created_at: "2026-12-18T10:15:00Z",
          },
          permissions: ["missions:view_assigned", "missions:update_progress"],
          redirect_to: "/rescue",
          csrf_token: "csrf-rescue-1",
        });
      }
      if (url.endsWith("/api/v1/dashboards/rescue")) {
        return jsonResponse({
          user: {
            id: "u-res",
            full_name: "Responder Alpha",
            email: "alpha@rescue.org",
            role: "RESCUE_MEMBER",
            is_active: true,
            is_verified: true,
            token_version: 1,
            created_at: "2026-12-18T10:15:00Z",
          },
          permissions: ["missions:view_assigned", "missions:update_progress"],
          assigned_missions_count: 0,
          completed_reports_count: 0,
        });
      }
      return jsonResponse({ detail: "Unhandled" }, 404);
    });

    renderAppAt("/rescue");

    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Rescue Team Dashboard" })).toBeInTheDocument()
    );
    await waitFor(() =>
      expect(screen.getByText("missions:view_assigned")).toBeInTheDocument()
    );
    expect(screen.getByText("missions:update_progress")).toBeInTheDocument();
  });
});
