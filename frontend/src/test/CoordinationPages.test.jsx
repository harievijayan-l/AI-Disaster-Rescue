import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "user-officer-1",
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

vi.mock("../components/map/CommandMap", () => ({
  CommandMap: ({ items, onSelectItem }) => (
    <div data-testid="mock-command-map">
      <span>Markers: {items.length}</span>
      {items.map((item) => (
        <button key={item.id} type="button" onClick={() => onSelectItem && onSelectItem(item)}>
          {item.code}
        </button>
      ))}
    </div>
  ),
}));

import { GisDisasterMapPage } from "../pages/GisDisasterMapPage";
import { RescueAssignmentPage } from "../pages/RescueAssignmentPage";
import { RescueTeamManagementPage } from "../pages/RescueTeamManagementPage";

function jsonResp(payload, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    })
  );
}

describe("Master Prompt 2 Coordination Pages", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders GIS map markers, invalid coordinate warning, and details on click", async () => {
    fetch.mockImplementation(() =>
      jsonResp({
        disasters: [
          {
            id: "evt-1",
            code: "EVT-101",
            layer_type: "disaster",
            title: "Flood Surge",
            category: "FLOOD",
            priority: "CRITICAL",
            marker_color: "#ef4444",
            status: "ACTIVE",
            latitude: 19.076,
            longitude: 72.877,
            timestamp: "2026-12-21T10:00:00Z",
            location_name: "River Dock, Metroville",
            details: { is_verified: true, affected_population_estimate: 500 },
          },
        ],
        sos_requests: [
          {
            id: "sos-1",
            code: "SOS-201",
            layer_type: "sos",
            title: "Roof Rescue",
            category: "Flood Rescue",
            priority: "CRITICAL",
            marker_color: "#ef4444",
            status: "PENDING",
            latitude: 19.08,
            longitude: 72.88,
            timestamp: "2026-12-21T10:05:00Z",
            location_name: "Sector 2",
            details: {
              priority_score: 88,
              people_count: 4,
              medical_assistance_needed: true,
              trapped_indoors: true,
              used_fallback: false,
            },
          },
        ],
        rescue_teams: [],
        invalid_or_missing_coords_count: 2,
        legend: {},
      })
    );

    render(
      <MemoryRouter>
        <GisDisasterMapPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText("Markers: 2")).toBeInTheDocument());
    expect(screen.getByText(/2 record\(s\) skipped due to missing or invalid/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "SOS-201" }));
    await waitFor(() => expect(screen.getByText("Priority Score: 88/100")).toBeInTheDocument());
    expect(screen.getByText("People Affected: 4")).toBeInTheDocument();
  });

  it("loads rescue teams and opens create modal with leader options", async () => {
    fetch.mockImplementation((url) => {
      if (String(url).includes("/leaders")) {
        return jsonResp([{ id: "ldr-1", full_name: "Leader Alpha", email: "alpha@agency.gov" }]);
      }
      return jsonResp([
        {
          id: "team-1",
          team_code: "TEAM-WATER-01",
          name: "Harbor Water Unit",
          specialization: "WATER_RESCUE",
          status: "AVAILABLE",
          capacity: 8,
          active_members_count: 6,
          skills: ["swift water"],
          equipment: ["zodiac boat"],
          is_active: true,
        },
      ]);
    });

    render(
      <MemoryRouter>
        <RescueTeamManagementPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText("TEAM-WATER-01")).toBeInTheDocument());
    expect(screen.getByText("Harbor Water Unit")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Add Rescue Team/i }));
    await waitFor(() => expect(screen.getByText("Register Rescue Team")).toBeInTheDocument());
    expect(screen.getByText(/Leader Alpha/i)).toBeInTheDocument();
  });

  it("shows ranked recommendations and validates mandatory cancellation reason", async () => {
    fetch.mockImplementation((url) => {
      const target = String(url);
      if (target.includes("/api/priority/requests")) {
        return jsonResp([
          {
            sos_id: "sos-1",
            request_code: "SOS-CRIT-1",
            emergency_type: "Flood Rescue",
            status: "PENDING",
            people_count: 4,
            priority_category: "CRITICAL",
            priority_score: 91,
            location_name: "Bridge Point",
          },
        ]);
      }
      if (target.includes("/recommendations/sos-1")) {
        return jsonResp({
          sos_id: "sos-1",
          request_code: "SOS-CRIT-1",
          emergency_type: "Flood Rescue",
          priority_category: "CRITICAL",
          priority_score: 91,
          requires_officer_approval: true,
          recommendations: [
            {
              team_id: "team-1",
              team_code: "TEAM-BEST",
              name: "Swift Boat Medics",
              specialization: "WATER_RESCUE",
              status: "AVAILABLE",
              is_active: true,
              capacity: 8,
              active_members_count: 6,
              active_assignments_count: 0,
              distance_km: 1.4,
              suitability_score: 95,
              is_eligible: true,
              already_assigned: false,
              reasons: ["Team is AVAILABLE for immediate dispatch (+30)"],
            },
          ],
        });
      }
      return jsonResp([
        {
          id: "mis-1",
          assignment_code: "MIS-001",
          sos_request_id: "sos-1",
          rescue_team_id: "team-1",
          status: "ASSIGNED",
          people_rescued: 0,
          dispatched_at: "2026-12-21T10:10:00Z",
          sos_request: { request_code: "SOS-CRIT-1" },
          rescue_team: { team_code: "TEAM-BEST", name: "Swift Boat Medics" },
        },
      ]);
    });

    render(
      <MemoryRouter>
        <RescueAssignmentPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText("MIS-001")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Recommend Teams/i }));
    await waitFor(() =>
      expect(screen.getByText(/Recommended Teams for SOS-CRIT-1/i)).toBeInTheDocument()
    );
    expect(screen.getByText("95/100")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Approve & Assign Team/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Cancel$/i }));
    const reasonInput = screen.getByPlaceholderText(/min 5 characters/i);
    fireEvent.change(reasonInput, { target: { value: "no" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Cancel/i }));
    await waitFor(() =>
      expect(screen.getByText(/at least 5 characters/i)).toBeInTheDocument()
    );
  });
});
