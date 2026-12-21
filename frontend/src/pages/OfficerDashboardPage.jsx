import { useCallback, useEffect, useState } from "react";
import { Activity, CheckSquare, RefreshCw, ShieldAlert, Users } from "lucide-react";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { PriorityQueuePanel } from "../components/priority/PriorityQueuePanel";
import { StatCard } from "../components/ui/StatCard";
import { fetchOfficerDashboard } from "../services/authService";

export function OfficerDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const payload = await fetchOfficerDashboard();
      setData(payload);
    } catch (err) {
      setError(err?.message || "Failed to load Officer dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return (
    <AuthenticatedShell
      title="Disaster Management Officer Dashboard"
      subtitle="Verify disaster reports, create rescue operations, and assign field rescue teams"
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
            Loading verified Officer command view from FastAPI...
          </div>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                title="Disaster Reports"
                value={data?.disaster_reports_count ?? 0}
                subtitle="Live reports stored in database"
                icon={ShieldAlert}
                accent="rose"
              />
              <StatCard
                title="Rescue Operations"
                value={data?.rescue_operations_count ?? 0}
                subtitle="Active dispatched missions"
                icon={Activity}
                accent="amber"
              />
              <StatCard
                title="Active Rescue Members"
                value={data?.active_rescue_members ?? 0}
                subtitle="Verified responders registered in DB"
                icon={Users}
                accent="sky"
              />
              <StatCard
                title="Active Citizens"
                value={data?.active_citizens ?? 0}
                subtitle="Registered citizen accounts in DB"
                icon={CheckSquare}
                accent="emerald"
              />
            </section>

            <PriorityQueuePanel />

            <section className="rounded-xl border border-slate-800 glass-panel p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Officer Authorization &amp; Operational Readiness
                  </h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Signed in as <span className="text-slate-200">{data?.user?.email}</span> (
                    {data?.user?.role}).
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
                    className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 font-mono text-xs text-amber-300"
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
