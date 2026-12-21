import { useCallback, useEffect, useState } from "react";
import { FileText, Radio, RefreshCw } from "lucide-react";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { StatCard } from "../components/ui/StatCard";
import { fetchCitizenDashboard } from "../services/authService";

export function CitizenDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const payload = await fetchCitizenDashboard();
      setData(payload);
    } catch (err) {
      setError(err?.message || "Failed to load Citizen dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return (
    <AuthenticatedShell
      title="Citizen Dashboard"
      subtitle="Submit disaster reports, view your own reports, and track personal assistance requests"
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
            Loading verified Citizen portal from FastAPI...
          </div>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2">
              <StatCard
                title="My Disaster Reports"
                value={data?.own_reports_count ?? 0}
                subtitle="Owned by your verified account (IDOR isolated)"
                icon={FileText}
                accent="amber"
              />
              <StatCard
                title="Tracked Assistance Requests"
                value={data?.own_requests_count ?? 0}
                subtitle="Personal rescue requests linked to your ID"
                icon={Radio}
                accent="sky"
              />
            </section>

            <section className="rounded-xl border border-slate-800 glass-panel p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">Citizen Access Scope</h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Signed in as <span className="text-slate-200">{data?.user?.email}</span>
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
                    className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 font-mono text-xs text-emerald-300"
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
