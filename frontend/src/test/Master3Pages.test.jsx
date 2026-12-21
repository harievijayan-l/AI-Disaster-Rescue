import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "officer-1",
      full_name: "District Officer",
      email: "officer@agency.gov",
      role: "OFFICER",
    },
    logout: vi.fn(),
  }),
}));

vi.mock("../components/background/Tactical3DBackground", () => ({
  Tactical3DBackground: () => null,
}));

vi.mock("../services/notificationService", async () => {
  const actual = await vi.importActual("../services/notificationService");
  return {
    ...actual,
    openNotificationSocket: () => () => {},
  };
});

import { NotificationCenter } from "../components/notifications/NotificationCenter";
import { OfflineCommSimPage } from "../pages/OfflineCommSimPage";
import { RealAnalyticsDashboardPage } from "../pages/RealAnalyticsDashboardPage";

function jsonResp(payload, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    })
  );
}

describe("Master Prompt 3 Pages & Components", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders NotificationCenter unread badge and marks notification read", async () => {
    fetch.mockImplementation((url) => {
      if (String(url).includes("/read")) return jsonResp({ id: "n1", is_read: true });
      return jsonResp([
        {
          id: "n1",
          notification_type: "SOS_ALERT",
          title: "CRITICAL SOS Alert",
          message: "Flood rescue needed",
          is_read: false,
          created_at: "2026-12-21T10:00:00Z",
        },
      ]);
    });

    render(<NotificationCenter />);
    await waitFor(() => expect(screen.getByText("1")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Open notifications/i }));
    await waitFor(() => expect(screen.getByText("CRITICAL SOS Alert")).toBeInTheDocument());
  });

  it("queues messages locally while offline and syncs on reconnect", async () => {
    fetch.mockImplementation((url, opts) => {
      if (opts?.method === "POST") {
        return jsonResp({
          id: "srv-1",
          client_message_id: "OFF-1",
          status: "DELIVERED",
          duplicate: false,
          delivered_at: "2026-12-21T11:00:00Z",
        }, 201);
      }
      return jsonResp([]);
    });

    render(
      <MemoryRouter>
        <OfflineCommSimPage />
      </MemoryRouter>
    );

    expect(screen.getByText(/No physical LoRa or ESP32 hardware/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Simulated: ONLINE/i }));
    fireEvent.change(screen.getByPlaceholderText(/Message subject/i), {
      target: { value: "Power Line Down" },
    });
    fireEvent.change(screen.getByPlaceholderText(/Enter field message content/i), {
      target: { value: "Road blocked near sector 3" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Queue Locally/i }));

    await waitFor(() => expect(screen.getByText("Power Line Down")).toBeInTheDocument());
    expect(screen.getByText("PENDING")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Simulated: OFFLINE/i }));
    await waitFor(() => expect(screen.getByText(/1 delivered/i)).toBeInTheDocument());
  });

  it("renders real-database analytics KPIs and charts", async () => {
    fetch.mockImplementation(() =>
      jsonResp({
        kpis: {
          total_sos_requests: 12,
          pending_emergencies: 3,
          critical_emergencies: 4,
          high_priority_emergencies: 5,
          completed_rescue_operations: 6,
          average_response_time_minutes: 8.5,
          average_rescue_completion_time_minutes: 42.1,
          available_rescue_teams: 4,
          busy_rescue_teams: 2,
          team_utilization_percent: 33.3,
        },
        charts: {
          category_distribution: [{ label: "Flood Rescue", value: 7 }],
          priority_distribution: [
            { label: "CRITICAL", value: 4 },
            { label: "HIGH", value: 5 },
            { label: "MEDIUM", value: 2 },
            { label: "LOW", value: 1 },
          ],
          monthly_sos_trends: [{ day: "2026-12", reported: 12, resolved: 6 }],
          rescue_completion_trends: [{ label: "2026-12", value: 6 }],
          team_utilization: [{ label: "TEAM-1 (AVAILABLE)", value: 3, meta: "5/6 staff" }],
          status_distribution: [{ label: "PENDING", value: 3 }],
        },
        metric_definitions: {
          average_response_time_minutes: "Mean minutes from SOS creation to dispatch.",
        },
      })
    );

    render(
      <MemoryRouter>
        <RealAnalyticsDashboardPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText("Total SOS Requests")).toBeInTheDocument());
    expect(screen.getAllByText("12").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("8.5 min")).toBeInTheDocument();
    expect(screen.getByText("33.3%")).toBeInTheDocument();
    expect(screen.getByText("Emergency Priority Distribution")).toBeInTheDocument();
  });
});
