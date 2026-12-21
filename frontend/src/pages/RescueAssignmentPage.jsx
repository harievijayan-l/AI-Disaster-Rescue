import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  History,
  Navigation,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  X,
  XCircle,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { PriorityBadge } from "../components/priority/PriorityBadge";
import { StatusBadge } from "../components/StatusBadge";
import {
  acceptRescueAssignment,
  cancelRescueAssignment,
  completeRescueAssignment,
  dispatchRescueTeam,
  fetchAssignments,
  fetchTeamRecommendations,
  updateAssignmentProgress,
} from "../services/coordinationService";
import { fetchPrioritizedRequests } from "../services/priorityService";

const TERMINAL_STATES = new Set(["COMPLETED", "ABORTED", "CANCELLED"]);

function assignmentTone(status) {
  switch (status) {
    case "COMPLETED":
      return "success";
    case "CANCELLED":
    case "ABORTED":
      return "error";
    case "IN_PROGRESS":
    case "ON_SITE":
    case "EN_ROUTE":
    case "ACCEPTED":
    case "ASSIGNED":
      return "info";
    default:
      return "warning";
  }
}

export function RescueAssignmentPage() {
  const { user } = useAuth();
  const isOfficer = user?.role === "ADMIN" || user?.role === "OFFICER";

  const [sosQueue, setSosQueue] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Advisory recommendation drawer state
  const [recLoading, setRecLoading] = useState(false);
  const [recData, setRecData] = useState(null);
  const [dispatchInstructions, setDispatchInstructions] = useState("");
  const [assigningTeamId, setAssigningTeamId] = useState(null);

  // Cancel modal state
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelError, setCancelError] = useState("");
  const [cancelling, setCancelling] = useState(false);

  // Complete modal state
  const [completeTarget, setCompleteTarget] = useState(null);
  const [rescuedCount, setRescuedCount] = useState("0");
  const [completeNotes, setCompleteNotes] = useState("");
  const [completeError, setCompleteError] = useState("");
  const [completing, setCompleting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [assignList, queueList] = await Promise.all([
        fetchAssignments(),
        isOfficer ? fetchPrioritizedRequests() : Promise.resolve([]),
      ]);
      setAssignments(Array.isArray(assignList) ? assignList : []);
      setSosQueue(
        Array.isArray(queueList)
          ? queueList.filter((item) => !["RESCUED", "CLOSED", "CANCELLED"].includes(item.status))
          : []
      );
    } catch (err) {
      setError(err?.message || "Failed to load rescue assignments.");
    } finally {
      setLoading(false);
    }
  }, [isOfficer]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRecommend = async (sosId) => {
    setRecLoading(true);
    setError("");
    setNotice("");
    setRecData(null);
    setDispatchInstructions("");
    try {
      const res = await fetchTeamRecommendations(sosId);
      setRecData(res);
    } catch (err) {
      setError(err?.message || "Could not load team recommendations.");
    } finally {
      setRecLoading(false);
    }
  };

  const handleApproveAndAssign = async (team) => {
    if (!recData) return;
    setAssigningTeamId(team.team_id);
    setError("");
    setNotice("");
    try {
      const created = await dispatchRescueTeam({
        sos_request_id: recData.sos_id,
        rescue_team_id: team.team_id,
        priority_rank: recData.priority_category === "CRITICAL" ? 1 : recData.priority_category === "HIGH" ? 2 : 3,
        instructions: dispatchInstructions.trim() || undefined,
      });
      setNotice(
        `Officer-approved dispatch created: ${created.assignment_code} (${team.team_code} → ${recData.request_code}).`
      );
      setRecData(null);
      await loadData();
    } catch (err) {
      setError(err?.message || "Dispatch failed.");
    } finally {
      setAssigningTeamId(null);
    }
  };

  const handleAccept = async (assignment) => {
    setError("");
    setNotice("");
    try {
      await acceptRescueAssignment(assignment.id);
      setNotice(`Mission ${assignment.assignment_code} accepted.`);
      await loadData();
    } catch (err) {
      setError(err?.message || "Failed to accept mission.");
    }
  };

  const handleStartProgress = async (assignment) => {
    setError("");
    setNotice("");
    try {
      await updateAssignmentProgress(assignment.id, {
        status: "IN_PROGRESS",
        notes: "Team actively executing rescue operations",
      });
      setNotice(`Mission ${assignment.assignment_code} moved to IN_PROGRESS.`);
      await loadData();
    } catch (err) {
      setError(err?.message || "Failed to update mission progress.");
    }
  };

  const handleSubmitComplete = async (evt) => {
    evt.preventDefault();
    if (!completeTarget) return;
    if (completeNotes.trim().length < 3) {
      setCompleteError("Please enter completion notes (at least 3 characters).");
      return;
    }
    setCompleting(true);
    setCompleteError("");
    try {
      await completeRescueAssignment(completeTarget.id, {
        status: "COMPLETED",
        people_rescued: Math.max(0, Number(rescuedCount) || 0),
        completion_notes: completeNotes.trim(),
      });
      setNotice(`Mission ${completeTarget.assignment_code} marked COMPLETED.`);
      setCompleteTarget(null);
      await loadData();
    } catch (err) {
      setCompleteError(err?.message || "Failed to complete mission.");
    } finally {
      setCompleting(false);
    }
  };

  const handleSubmitCancel = async (evt) => {
    evt.preventDefault();
    if (!cancelTarget) return;
    if (cancelReason.trim().length < 5) {
      setCancelError("Cancellation reason must be at least 5 characters.");
      return;
    }
    setCancelling(true);
    setCancelError("");
    try {
      await cancelRescueAssignment(cancelTarget.id, cancelReason.trim());
      setNotice(`Mission ${cancelTarget.assignment_code} cancelled with audit reason logged.`);
      setCancelTarget(null);
      setCancelReason("");
      await loadData();
    } catch (err) {
      setCancelError(err?.message || "Failed to cancel mission.");
    } finally {
      setCancelling(false);
    }
  };

  return (
    <AuthenticatedShell
      title="Rescue Assignment & Coordination"
      subtitle="Intelligent team recommendations with mandatory officer approval, assignment confirmation, and live status tracking."
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-200">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Human-in-the-loop: teams are never auto-assigned without officer approval
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/assignments/history"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
            >
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              Assignment History
            </Link>
            <button
              type="button"
              onClick={loadData}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>

        {notice && (
          <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
            {notice}
          </div>
        )}
        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {isOfficer && (
          <section className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
              <Sparkles className="h-4 w-4 text-sky-400" aria-hidden="true" />
              Prioritized SOS Requests Awaiting Dispatch ({sosQueue.length})
            </h2>
            {loading ? (
              <p className="text-xs text-slate-400">Loading prioritized SOS requests...</p>
            ) : sosQueue.length === 0 ? (
              <p className="text-xs text-slate-400">No open SOS requests require dispatch.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                    <tr>
                      <th className="py-2 pr-3">SOS</th>
                      <th className="py-2 pr-3">Priority</th>
                      <th className="py-2 pr-3">People</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Location</th>
                      <th className="py-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {sosQueue.map((sos) => (
                      <tr key={sos.sos_id} className="text-slate-200">
                        <td className="py-2.5 pr-3">
                          <p className="font-mono text-[11px] text-sky-400">{sos.request_code}</p>
                          <p className="font-medium text-white">{sos.emergency_type}</p>
                        </td>
                        <td className="py-2.5 pr-3">
                          <PriorityBadge category={sos.priority_category} score={sos.priority_score} />
                        </td>
                        <td className="py-2.5 pr-3">{sos.people_count}</td>
                        <td className="py-2.5 pr-3">{sos.status}</td>
                        <td className="py-2.5 pr-3 text-slate-400">
                          {sos.location_name || sos.city || "Coordinates unavailable"}
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            type="button"
                            onClick={() => handleRecommend(sos.sos_id)}
                            disabled={recLoading}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-[11px] font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-60"
                          >
                            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                            Recommend Teams
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}

        {recLoading && (
          <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-4 text-xs text-sky-200">
            Computing advisory team rankings using priority, distance, availability, skills, equipment, and capacity...
          </div>
        )}

        {recData && (
          <section className="space-y-3 rounded-2xl border border-sky-500/40 bg-slate-900/90 p-4 text-xs">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-white">
                  Recommended Teams for {recData.request_code} ({recData.emergency_type})
                </h3>
                <p className="text-slate-400">
                  Priority: {recData.priority_category} ({recData.priority_score}/100) · Explicit
                  officer approval required before dispatch.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setRecData(null)}
                aria-label="Close recommendations"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <input
              type="text"
              value={dispatchInstructions}
              onChange={(e) => setDispatchInstructions(e.target.value)}
              placeholder="Optional dispatch instructions for the selected team..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 placeholder:text-slate-500"
            />

            {recData.recommendations.length === 0 ? (
              <p className="text-slate-400">No rescue teams are registered yet.</p>
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {recData.recommendations.map((team) => (
                  <div
                    key={team.team_id}
                    className={`rounded-xl border p-3.5 ${
                      team.is_eligible
                        ? "border-slate-700 bg-slate-950/80"
                        : "border-slate-800/80 bg-slate-950/40 opacity-75"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-mono text-[11px] text-sky-400">{team.team_code}</p>
                        <h4 className="font-semibold text-white">{team.name}</h4>
                        <p className="text-[11px] text-slate-400">
                          {team.specialization} · {team.status} ·{" "}
                          {team.distance_km !== null ? `${team.distance_km} km` : "Distance N/A"}
                        </p>
                      </div>
                      <span className="rounded-lg border border-sky-500/40 bg-sky-500/15 px-2.5 py-1 font-mono text-xs font-semibold text-sky-200">
                        {team.suitability_score}/100
                      </span>
                    </div>

                    <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-slate-300">
                      {team.reasons.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>

                    <div className="mt-3 flex justify-end">
                      {team.is_eligible ? (
                        <button
                          type="button"
                          onClick={() => handleApproveAndAssign(team)}
                          disabled={assigningTeamId === team.team_id}
                          className="rounded-lg bg-sky-500 px-3 py-1.5 text-[11px] font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-60"
                        >
                          {assigningTeamId === team.team_id
                            ? "Dispatching..."
                            : "Approve & Assign Team"}
                        </button>
                      ) : (
                        <span className="text-[11px] text-slate-400">
                          {team.already_assigned ? "Already assigned" : "Unavailable for dispatch"}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        <section className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <ClipboardList className="h-4 w-4 text-sky-400" aria-hidden="true" />
            Rescue Assignments ({assignments.length})
          </h2>

          {loading ? (
            <p className="text-xs text-slate-400">Loading assignments...</p>
          ) : assignments.length === 0 ? (
            <p className="text-xs text-slate-400">No rescue assignments recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] text-left text-xs">
                <thead className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Mission</th>
                    <th className="py-2 pr-3">SOS Request</th>
                    <th className="py-2 pr-3">Rescue Team</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Dispatched</th>
                    <th className="py-2 text-right">Workflow Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {assignments.map((a) => {
                    const isTerminal = TERMINAL_STATES.has(a.status);
                    return (
                      <tr key={a.id} className="text-slate-200">
                        <td className="py-2.5 pr-3 font-mono text-sky-400">{a.assignment_code}</td>
                        <td className="py-2.5 pr-3">
                          {a.sos_request?.request_code || a.sos_request_id}
                        </td>
                        <td className="py-2.5 pr-3">
                          {a.rescue_team
                            ? `${a.rescue_team.team_code} · ${a.rescue_team.name}`
                            : a.rescue_team_id}
                        </td>
                        <td className="py-2.5 pr-3">
                          <StatusBadge tone={assignmentTone(a.status)} label={a.status} />
                        </td>
                        <td className="py-2.5 pr-3 text-slate-400">
                          {new Date(a.dispatched_at).toLocaleString()}
                        </td>
                        <td className="py-2.5 text-right">
                          {isTerminal ? (
                            <span className="text-[11px] text-slate-500">Closed</span>
                          ) : (
                            <div className="inline-flex flex-wrap justify-end gap-1.5">
                              {a.status === "ASSIGNED" && (
                                <button
                                  type="button"
                                  onClick={() => handleAccept(a)}
                                  className="inline-flex items-center gap-1 rounded-md border border-sky-500/40 bg-sky-500/15 px-2.5 py-1 text-[11px] text-sky-200 hover:bg-sky-500/25"
                                >
                                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                                  Accept
                                </button>
                              )}
                              {["ASSIGNED", "ACCEPTED", "EN_ROUTE", "ON_SITE"].includes(a.status) && (
                                <button
                                  type="button"
                                  onClick={() => handleStartProgress(a)}
                                  className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/15 px-2.5 py-1 text-[11px] text-amber-200 hover:bg-amber-500/25"
                                >
                                  <Navigation className="h-3 w-3" aria-hidden="true" />
                                  In Progress
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={() => {
                                  setCompleteTarget(a);
                                  setRescuedCount(String(a.people_rescued || 0));
                                  setCompleteNotes("");
                                  setCompleteError("");
                                }}
                                className="rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-[11px] text-emerald-200 hover:bg-emerald-500/25"
                              >
                                Complete
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setCancelTarget(a);
                                  setCancelReason("");
                                  setCancelError("");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 text-[11px] text-rose-200 hover:bg-rose-500/25"
                              >
                                <XCircle className="h-3 w-3" aria-hidden="true" />
                                Cancel
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {completeTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleSubmitComplete}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-700 bg-slate-900 p-5 text-xs"
          >
            <h3 className="text-sm font-semibold text-white">
              Complete Mission {completeTarget.assignment_code}
            </h3>
            {completeError && (
              <p className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-rose-200">
                {completeError}
              </p>
            )}
            <label className="block space-y-1">
              <span className="text-slate-300">People Rescued</span>
              <input
                type="number"
                min={0}
                value={rescuedCount}
                onChange={(e) => setRescuedCount(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-slate-300">Completion Notes *</span>
              <textarea
                required
                rows={3}
                value={completeNotes}
                onChange={(e) => setCompleteNotes(e.target.value)}
                placeholder="Summarize outcome and handover status..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </label>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setCompleteTarget(null)}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-300"
              >
                Close
              </button>
              <button
                type="submit"
                disabled={completing}
                className="rounded-lg bg-emerald-500 px-3 py-1.5 font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
              >
                {completing ? "Saving..." : "Confirm Completed"}
              </button>
            </div>
          </form>
        </div>
      )}

      {cancelTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleSubmitCancel}
            className="w-full max-w-md space-y-3 rounded-2xl border border-slate-700 bg-slate-900 p-5 text-xs"
          >
            <h3 className="text-sm font-semibold text-white">
              Cancel Mission {cancelTarget.assignment_code}
            </h3>
            {cancelError && (
              <p className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-rose-200">
                {cancelError}
              </p>
            )}
            <label className="block space-y-1">
              <span className="text-slate-300">Mandatory Cancellation Reason *</span>
              <textarea
                required
                rows={3}
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                placeholder="Explain why this assignment is being cancelled (min 5 characters)..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
              />
            </label>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setCancelTarget(null)}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-300"
              >
                Close
              </button>
              <button
                type="submit"
                disabled={cancelling}
                className="rounded-lg bg-rose-500 px-3 py-1.5 font-semibold text-white hover:bg-rose-400 disabled:opacity-60"
              >
                {cancelling ? "Cancelling..." : "Confirm Cancel"}
              </button>
            </div>
          </form>
        </div>
      )}
    </AuthenticatedShell>
  );
}
