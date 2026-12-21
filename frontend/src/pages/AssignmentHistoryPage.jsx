import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowLeft, ChevronDown, ChevronUp, History, RefreshCw } from "lucide-react";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { StatusBadge } from "../components/StatusBadge";
import { fetchAssignmentHistory, fetchAssignments } from "../services/coordinationService";

const STATUS_OPTIONS = [
  "ALL",
  "COMPLETED",
  "CANCELLED",
  "ABORTED",
  "IN_PROGRESS",
  "ON_SITE",
  "EN_ROUTE",
  "ACCEPTED",
  "ASSIGNED",
];

function toneForStatus(status) {
  switch (status) {
    case "COMPLETED":
      return "success";
    case "CANCELLED":
    case "ABORTED":
      return "error";
    case "IN_PROGRESS":
    case "ACCEPTED":
    case "ASSIGNED":
      return "info";
    default:
      return "warning";
  }
}

export function AssignmentHistoryPage() {
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedId, setExpandedId] = useState(null);
  const [auditMap, setAuditMap] = useState({});

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const list = await fetchAssignments({ status: statusFilter });
      setAssignments(Array.isArray(list) ? list : []);
    } catch (err) {
      setError(err?.message || "Failed to load assignment history.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const toggleExpand = async (assignmentId) => {
    if (expandedId === assignmentId) {
      setExpandedId(null);
      return;
    }
    setExpandedId(assignmentId);
    if (!auditMap[assignmentId]) {
      try {
        const trail = await fetchAssignmentHistory(assignmentId);
        setAuditMap((prev) => ({ ...prev, [assignmentId]: Array.isArray(trail) ? trail : [] }));
      } catch {
        setAuditMap((prev) => ({ ...prev, [assignmentId]: [] }));
      }
    }
  };

  return (
    <AuthenticatedShell
      title="Assignment History & Audit Trail"
      subtitle="Review mission timelines, completion outcomes, cancellation reasons, and responsible status transitions."
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/assignments"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-sky-300 hover:text-sky-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Rescue Assignments
          </Link>

          <div className="flex items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter assignment history by status"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100"
            >
              {STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  {st === "ALL" ? "All Statuses" : st}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={loadHistory}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <div className="space-y-3">
          {loading ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-8 text-center text-sm text-slate-400">
              Loading assignment history...
            </div>
          ) : assignments.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-8 text-center text-sm text-slate-400">
              <History className="mx-auto mb-2 h-6 w-6 text-slate-500" aria-hidden="true" />
              No assignments match the selected status filter.
            </div>
          ) : (
            assignments.map((a) => {
              const isOpen = expandedId === a.id;
              const trail = auditMap[a.id] || [];
              return (
                <div
                  key={a.id}
                  className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-mono text-sky-400">{a.assignment_code}</p>
                      <p className="font-semibold text-white">
                        {a.rescue_team
                          ? `${a.rescue_team.team_code} · ${a.rescue_team.name}`
                          : a.rescue_team_id}{" "}
                        → {a.sos_request?.request_code || a.sos_request_id}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        Dispatched: {new Date(a.dispatched_at).toLocaleString()}
                        {a.accepted_at ? ` · Accepted: ${new Date(a.accepted_at).toLocaleString()}` : ""}
                        {a.completed_at ? ` · Closed: ${new Date(a.completed_at).toLocaleString()}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-200">
                        Rescued: {a.people_rescued}
                      </span>
                      <StatusBadge tone={toneForStatus(a.status)} label={a.status} />
                      <button
                        type="button"
                        onClick={() => toggleExpand(a.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-800"
                      >
                        Audit
                        {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                      </button>
                    </div>
                  </div>

                  {a.cancellation_reason && (
                    <p className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-[11px] text-rose-200">
                      Cancellation reason: {a.cancellation_reason}
                    </p>
                  )}
                  {a.completion_notes && (
                    <p className="mt-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[11px] text-emerald-200">
                      Completion notes: {a.completion_notes}
                    </p>
                  )}

                  {isOpen && (
                    <div className="mt-3 border-t border-slate-800 pt-3">
                      <p className="mb-2 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                        Status Audit Trail
                      </p>
                      {trail.length === 0 ? (
                        <p className="text-slate-400">No audit entries available.</p>
                      ) : (
                        <ul className="space-y-1.5">
                          {trail.map((entry) => (
                            <li
                              key={entry.id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-1.5"
                            >
                              <span className="text-slate-200">
                                <strong>
                                  {entry.previous_status || "NEW"} → {entry.new_status}
                                </strong>
                                {entry.change_reason ? ` — ${entry.change_reason}` : ""}
                              </span>
                              <span className="text-[10px] text-slate-500">
                                {new Date(entry.created_at).toLocaleString()}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </AuthenticatedShell>
  );
}
