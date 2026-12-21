import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, BarChart3, Download, RefreshCw } from "lucide-react";
import {
  AreaTrendChart,
  DonutBreakdownChart,
  HorizontalBarChart,
} from "../components/charts/SvgCharts";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { buildAnalyticsCsvUrl, fetchAnalyticsSummary } from "../services/analyticsService";

const PRIORITY_COLORS = {
  CRITICAL: "#ef4444",
  HIGH: "#f97316",
  MEDIUM: "#eab308",
  LOW: "#22c55e",
};

const STATUS_COLORS = ["#38bdf8", "#f59e0b", "#10b981", "#f43f5e", "#a855f7", "#94a3b8"];

export function RealAnalyticsDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const activeFilters = {
    start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
    end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
    category: category || undefined,
    priority,
    status: statusFilter,
  };

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetchAnalyticsSummary({
        start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
        end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
        category: category || undefined,
        priority,
        status: statusFilter,
      });
      setData(res);
    } catch (err) {
      setError(err?.message || "Failed to load analytics from database.");
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate, category, priority, statusFilter]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const handleExportCsv = async () => {
    setError("");
    try {
      const resp = await fetch(buildAnalyticsCsvUrl(activeFilters), { credentials: "include" });
      if (!resp.ok) throw new Error(`CSV export failed (HTTP ${resp.status})`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "disaster_analytics_export.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err?.message || "Could not export analytics CSV.");
    }
  };

  const kpis = data?.kpis;
  const charts = data?.charts;
  const defs = data?.metric_definitions || {};

  return (
    <AuthenticatedShell
      title="Operational Analytics Dashboard"
      subtitle="All KPIs, trends, utilization metrics, and CSV exports are computed directly from database records."
    >
      <div className="space-y-5">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs">
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              aria-label="Start date"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-100"
            />
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              aria-label="End date"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-100"
            />
            <input
              type="text"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Category filter..."
              aria-label="Filter analytics by category"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-100"
            />
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              aria-label="Filter analytics by priority"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-100"
            >
              <option value="ALL">All Priorities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter analytics by status"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-100"
            >
              <option value="ALL">All Statuses</option>
              <option value="PENDING">Pending</option>
              <option value="TRIAGED">Triaged</option>
              <option value="DISPATCHED">Dispatched</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="RESCUED">Rescued</option>
              <option value="CLOSED">Closed</option>
            </select>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={loadAnalytics}
                className="flex flex-1 items-center justify-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-slate-200 hover:bg-slate-800"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Refresh
              </button>
              <button
                type="button"
                onClick={handleExportCsv}
                className="flex flex-1 items-center justify-center gap-1 rounded-lg bg-sky-500 px-2.5 py-2 font-semibold text-slate-950 hover:bg-sky-400"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                CSV
              </button>
            </div>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-10 text-center text-sm text-slate-400">
            Computing real-time metrics from database...
          </div>
        ) : !kpis ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-10 text-center text-sm text-slate-400">
            <BarChart3 className="mx-auto mb-2 h-6 w-6 text-slate-500" aria-hidden="true" />
            No analytics data available.
          </div>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {[
                { label: "Total SOS Requests", value: kpis.total_sos_requests, tone: "text-white" },
                { label: "Pending Emergencies", value: kpis.pending_emergencies, tone: "text-amber-300" },
                { label: "Critical Emergencies", value: kpis.critical_emergencies, tone: "text-rose-400" },
                { label: "High-Priority SOS", value: kpis.high_priority_emergencies, tone: "text-orange-300" },
                { label: "Completed Rescues", value: kpis.completed_rescue_operations, tone: "text-emerald-300" },
                {
                  label: "Avg Response Time",
                  value:
                    kpis.average_response_time_minutes !== null
                      ? `${kpis.average_response_time_minutes} min`
                      : "N/A",
                  tone: "text-sky-300",
                },
                {
                  label: "Avg Completion Time",
                  value:
                    kpis.average_rescue_completion_time_minutes !== null
                      ? `${kpis.average_rescue_completion_time_minutes} min`
                      : "N/A",
                  tone: "text-sky-300",
                },
                { label: "Available Teams", value: kpis.available_rescue_teams, tone: "text-emerald-300" },
                { label: "Busy (Deployed) Teams", value: kpis.busy_rescue_teams, tone: "text-amber-300" },
                {
                  label: "Team Utilization",
                  value: `${kpis.team_utilization_percent}%`,
                  tone: "text-white",
                },
              ].map((card) => (
                <div
                  key={card.label}
                  className="rounded-xl border border-slate-800/90 bg-slate-900/75 p-4"
                >
                  <p className="text-[11px] text-slate-400">{card.label}</p>
                  <p className={`mt-1 font-mono text-2xl font-bold ${card.tone}`}>{card.value}</p>
                </div>
              ))}
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <DonutBreakdownChart
                title="Emergency Priority Distribution"
                subtitle="Latest priority assessments from database"
                segments={(charts?.priority_distribution || []).map((p) => ({
                  label: p.label,
                  value: p.value,
                  color: PRIORITY_COLORS[p.label] || "#94a3b8",
                }))}
              />

              <DonutBreakdownChart
                title="Emergency Status Distribution"
                subtitle="Current lifecycle stage of filtered SOS records"
                segments={(charts?.status_distribution || []).map((s, idx) => ({
                  label: s.label,
                  value: s.value,
                  color: STATUS_COLORS[idx % STATUS_COLORS.length],
                }))}
              />

              <HorizontalBarChart
                title="Emergency Category Distribution"
                subtitle="SOS volume grouped by emergency type"
                items={(charts?.category_distribution || []).length > 0 ? charts.category_distribution : [{ label: "No records", value: 0 }]}
              />

              <HorizontalBarChart
                title="Team Utilization (Assignments per Active Team)"
                subtitle="Active rescue teams ranked by filtered mission count"
                items={(charts?.team_utilization || []).length > 0 ? charts.team_utilization : [{ label: "No active teams", value: 0 }]}
              />

              {(charts?.monthly_sos_trends || []).length > 0 ? (
                <AreaTrendChart
                  title="Monthly SOS Trends"
                  subtitle="Reported vs resolved SOS requests per month"
                  data={charts.monthly_sos_trends}
                />
              ) : (
                <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/50 p-6 text-xs text-slate-400">
                  No monthly SOS trend records match the current filters.
                </div>
              )}

              <HorizontalBarChart
                title="Rescue Completion Trends"
                subtitle="COMPLETED missions grouped by month"
                items={
                  (charts?.rescue_completion_trends || []).length > 0
                    ? charts.rescue_completion_trends.map((item) => ({
                        ...item,
                        barClass: "bg-emerald-400",
                      }))
                    : [{ label: "No completed rescues yet", value: 0 }]
                }
              />
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-[11px] text-slate-400">
              <p className="font-semibold text-slate-200">Metric Definitions</p>
              <ul className="mt-1.5 list-disc space-y-0.5 pl-4">
                {Object.entries(defs).map(([key, text]) => (
                  <li key={key}>
                    <span className="font-mono text-slate-300">{key}</span>: {text}
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </div>
    </AuthenticatedShell>
  );
}
