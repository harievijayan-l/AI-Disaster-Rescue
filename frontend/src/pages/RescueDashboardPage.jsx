import { useCallback, useEffect, useState } from "react";
import { ClipboardCheck, Compass, RefreshCw } from "lucide-react";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { StatCard } from "../components/ui/StatCard";
import { fetchRescueDashboard } from "../services/authService";

export function RescueDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const payload = await fetchRescueDashboard();
      setData(payload);
    } catch (err) {
      setError(err?.message || "Failed to load Rescue Team dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return (
    <AuthenticatedShell
      title="Rescue Team Dashboard"
      subtitle="View assigned rescue missions, update mission progress, and submit completion reports"
    >
      <div className="space-y-6">
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div
            role="status"
            className="flex items-center justify-center rounded-xl border border-slate-800 glass-panel p-12 text-sm text-slate-300"
          >
            Loading verified Rescue Team missions from FastAPI...
          </div>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2">
              <StatCard
                title="Assigned Rescue Missions"
                value={data?.assigned_missions_count ?? 0}
                subtitle="Missions explicitly assigned to your unit"
                icon={Compass}
                accent="sky"
              />
              <StatCard
                title="Submitted Completion Reports"
                value={data?.completed_reports_count ?? 0}
                subtitle="Field mission reports filed in database"
                icon={ClipboardCheck}
                accent="emerald"
              />
            </section>

            <section className="rounded-xl border border-slate-800 glass-panel p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">Responder Mission Scope</h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Active unit account: <span className="text-slate-200">{data?.user?.email}</span>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={loadDashboard}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Refresh
                </button>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {(data?.permissions || []).map((perm) => (
                  <span
                    key={perm}
                    className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2.5 py-1 font-mono text-xs text-sky-300"
                  >
                    {perm}
                  </span>
                ))}
              </div>
            </section>
          </>
        )}
      </div>
    </AuthenticatedShell>
  );
}
