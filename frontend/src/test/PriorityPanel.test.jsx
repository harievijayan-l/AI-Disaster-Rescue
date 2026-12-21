import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PriorityQueuePanel } from "../components/priority/PriorityQueuePanel";

function jsonResp(payload, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    })
  );
}

const SAMPLE_ITEMS = [
  {
    sos_id: "sos-crit-1",
    request_code: "SOS-2026-CRIT",
    emergency_type: "Collapsed Structure",
    description: "People trapped indoors",
    status: "PENDING",
    reported_urgency: "CRITICAL",
    people_count: 4,
    medical_assistance_needed: true,
    trapped_indoors: true,
    location_name: "Sector 4",
    city: "Portland",
    waiting_time_minutes: 10,
    priority_score: 92,
    priority_category: "CRITICAL",
    reasons: ["High-lethality emergency category (+18)", "Medical assistance required (+15)"],
    factor_breakdown: {
      emergency_category: 18,
      predicted_severity: 22,
      people_affected: 5,
      medical_assistance: 15,
      life_threatening_conditions: 12,
      waiting_time: 0,
      location_and_hazard: 10,
    },
    ai_prediction: {
      ai_available: true,
      model_name: "Logistic Regression",
      predicted_severity_level: "RED",
      score_calibration_notice: "Uncalibrated model output scores (not calibrated real-world probabilities).",
      used_fallback: false,
      fallback_reason: null,
    },
    recommended_action: "Immediate Officer Verification & Priority Dispatch.",
    is_override: false,
    override_reason: null,
  },
  {
    sos_id: "sos-low-1",
    request_code: "SOS-2026-LOW",
    emergency_type: "Supply Inquiry",
    description: "Water delivery time check",
    status: "PENDING",
    reported_urgency: "LOW",
    people_count: 1,
    medical_assistance_needed: false,
    trapped_indoors: false,
    location_name: "Oakridge",
    city: "Portland",
    waiting_time_minutes: 40,
    priority_score: 21,
    priority_category: "LOW",
    reasons: ["Missing required ML input feature(s): disaster_type"],
    factor_breakdown: {
      emergency_category: 5,
      predicted_severity: 3,
      people_affected: 2,
      medical_assistance: 0,
      life_threatening_conditions: 0,
      waiting_time: 4,
      location_and_hazard: 0,
    },
    ai_prediction: {
      ai_available: false,
      model_name: null,
      predicted_severity_level: null,
      score_calibration_notice: "Uncalibrated model output scores (not calibrated real-world probabilities).",
      used_fallback: true,
      fallback_reason: "Missing required ML input feature(s): disaster_type",
    },
    recommended_action: "Routine Monitoring & Follow-up.",
    is_override: false,
    override_reason: null,
  },
];

describe("PriorityQueuePanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays sorted priorities, AI/fallback badges, reasons, override validation, and FIFO benchmark", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((url, options = {}) => {
      if (String(url).includes("/api/priority/requests")) {
        return jsonResp(SAMPLE_ITEMS);
      }
      if (String(url).includes("/api/priority/benchmark")) {
        return jsonResp({
          scenario_count: 2,
          fifo_metrics: { strategy: "FIFO", avg_critical_rank: 2.0, critical_in_top_3: 1, medical_in_top_3: 1 },
          proposed_metrics: { strategy: "AI-Assisted", avg_critical_rank: 1.0, critical_in_top_3: 2, medical_in_top_3: 2 },
          scenarios: [
            {
              scenario_id: "SCN-06",
              label: "Cardiac emergency",
              priority_category: "CRITICAL",
              priority_score: 94,
              waiting_time_minutes: 5,
              fifo_rank: 8,
              proposed_rank: 1,
              rank_delta: 7,
            },
          ],
        });
      }
      if (String(url).includes("/override") && options.method === "PATCH") {
        return jsonResp({ ...SAMPLE_ITEMS[1], priority_category: "HIGH", priority_score: 70, is_override: true });
      }
      return jsonResp({ detail: "Not mocked" }, 404);
    });

    render(<PriorityQueuePanel />);

    await waitFor(() => expect(screen.getByText("SOS-2026-CRIT")).toBeInTheDocument());
    expect(screen.getByText("AI: RED")).toBeInTheDocument();
    expect(screen.getByText("Fallback Rules")).toBeInTheDocument();

    // Expand reasons
    const whyButtons = screen.getAllByRole("button", { name: /Why\?/i });
    fireEvent.click(whyButtons[0]);
    expect(screen.getByText(/Medical assistance required/i)).toBeInTheDocument();
    expect(screen.getByText(/Uncalibrated model output scores/i)).toBeInTheDocument();

    // Filter click
    fireEvent.click(screen.getByRole("button", { name: "CRITICAL" }));
    await waitFor(() =>
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining("/api/priority/requests?category=CRITICAL"),
        expect.anything()
      )
    );

    // FIFO comparison
    fireEvent.click(screen.getByRole("button", { name: /Compare vs FIFO/i }));
    await waitFor(() => expect(screen.getByText(/SCN-06: Cardiac emergency/i)).toBeInTheDocument());

    // Override modal enforces mandatory reason
    const overrideButtons = screen.getAllByRole("button", { name: /Override/i });
    fireEvent.click(overrideButtons[1]);
    fireEvent.change(screen.getByLabelText(/Mandatory Override Reason/i), { target: { value: "no" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Override/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/at least 5 characters/i);

    fireEvent.change(screen.getByLabelText(/Mandatory Override Reason/i), {
      target: { value: "Caller reported insulin emergency." },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save Override/i }));
    await waitFor(() =>
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining("/api/priority/sos-low-1/override"),
        expect.objectContaining({ method: "PATCH" })
      )
    );
  });
});
