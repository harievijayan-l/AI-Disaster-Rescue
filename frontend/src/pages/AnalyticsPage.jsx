import { useMemo, useState } from "react";
import { BarChart3, Clock, Download, Gauge, TrendingUp } from "lucide-react";
import {
  AreaTrendChart,
  DonutBreakdownChart,
  HorizontalBarChart,
} from "../components/charts/SvgCharts";
import { DataTable } from "../components/ui/DataTable";
import { StatCard } from "../components/ui/StatCard";
import {
  MOCK_ANALYTICS_TREND,
  MOCK_RESPONSE_BY_TYPE,
} from "../mocks/commandCenterData";

export function AnalyticsPage({ disasters, sosRequests, rescueTeams }) {
  const [selectedHazard, setSelectedHazard] = useState("All");

  const hazardTypes = useMemo(
    () => ["All", ...new Set(disasters.map((d) => d.type))],
    [disasters]
  );

  const scopedDisasters = useMemo(
    () =>
      selectedHazard === "All"
        ? disasters
        : disasters.filter((d) => d.type === selectedHazard),
    [disasters, selectedHazard]
  );

  const avgTriageScore = scopedDisasters.length
    ? Math.round(
        scopedDisasters.reduce((sum, d) => sum + d.priorityScore, 0) /
          scopedDisasters.length
      )
    : 0;

  const resolvedSosShare = sosRequests.length
    ? Math.round(
        (sosRequests.filter((s) => s.status === "Resolved").length /
          sosRequests.length) *
          100
      )
    : 0;

  const deployedShare = rescueTeams.length
    ? Math.round(
        (rescueTeams.filter((t) => t.status === "Deployed").length /
          rescueTeams.length) *
          100
      )
    : 0;

  const highSeverityCount = scopedDisasters.filter(
    (d) => d.severity === "Critical" || d.severity === "High"
  ).length;

  const responseChartItems = MOCK_RESPONSE_BY_TYPE.filter(
    (item) => selectedHazard === "All" || item.label === selectedHazard
  ).map((item) => ({
    label: item.label,
    value: item.avgMinutes,
    meta: `${item.incidents} incidents`,
    barClass: item.avgMinutes > 22 ? "bg-amber-400" : "bg-sky-400",
  }));

  const teamStatusSegments = [
    {
      label: "Available",
      value: rescueTeams.filter((t) => t.status === "Available").length,
      color: "#34d399",
    },
    {
      label: "Deployed",
      value: rescueTeams.filter((t) => t.status === "Deployed").length,
      color: "#38bdf8",
    },
    {
      label: "Standby",
      value: rescueTeams.filter((t) => t.status === "Standby").length,
      color: "#fbbf24",
    },
    {
      label: "Maintenance",
      value: rescueTeams.filter((t) => t.status === "Maintenance").length,
      color: "#64748b",
    },
  ];

  const handleExportSnapshot = () => {
    const payload = {
      exportedAtUtc: new Date().toISOString(),
      mode: "mock-ui-prototype",
      hazardFilter: selectedHazard,
      disasters: scopedDisasters,
      sosRequests,
      rescueTeams,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `disaster-command-snapshot-${selectedHazard.toLowerCase()}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const sectorColumns = [
    { key: "id", header: "Incident ID" },
    { key: "location", header: "Sector / Location" },
    { key: "type", header: "Hazard" },
    {
      key: "affectedEstimate",
      header: "Est. Exposed",
      render: (row) => (
        <span className="font-mono text-slate-200">
          {row.affectedEstimate.toLocaleString()}
        </span>
      ),
    },
    {
      key: "priorityScore",
      header: "Mock Triage Index",
      render: (row) => <span className="font-mono text-sky-300">{row.priorityScore}/100</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/90 glass-panel px-5 py-3.5">
        <div>
          <p className="text-sm font-medium text-white">Operational Analytics Scope</p>
          <p className="text-xs text-slate-400">
            Mock prototype metrics only — real Scikit-learn model validation metrics will replace
            these after dataset training.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-slate-300">
            Hazard Filter:
            <select
              aria-label="Analytics hazard filter"
              value={selectedHazard}
              onChange={(e) => setSelectedHazard(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-white"
            >
              {hazardTypes.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            onClick={handleExportSnapshot}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/40 hover:text-sky-300"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export Snapshot
          </button>
        </div>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Avg Mock Triage Index"
          value={`${avgTriageScore}/100`}
          subtitle="Across filtered mock incidents"
          icon={Gauge}
          accent="sky"
        />
        <StatCard
          title="High / Critical Share"
          value={`${highSeverityCount}/${scopedDisasters.length}`}
          subtitle="Incidents flagged Priority 1–2"
          icon={TrendingUp}
          accent="rose"
        />
        <StatCard
          title="SOS Closure Rate"
          value={`${resolvedSosShare}%`}
          subtitle="Resolved vs total SOS intake (mock)"
          icon={Clock}
          accent="emerald"
        />
        <StatCard
          title="Fleet Utilization"
          value={`${deployedShare}%`}
          subtitle="Rescue units currently active in field"
          icon={BarChart3}
          accent="amber"
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <AreaTrendChart
          title="Incident Intake vs Resolution (7 Days)"
          subtitle="Simulated regional dispatch volume"
          data={MOCK_ANALYTICS_TREND}
        />
        <HorizontalBarChart
          title="Mock Mean Dispatch Latency by Hazard"
          subtitle="Minutes from SOS receipt to unit arrival (mock benchmark)"
          items={responseChartItems}
          valueUnit=" min"
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-3">
        <DonutBreakdownChart
          title="Rescue Fleet Readiness"
          subtitle="Live UI state across rescue units"
          segments={teamStatusSegments}
        />
        <div className="lg:col-span-2">
          <DataTable columns={sectorColumns} rows={scopedDisasters} />
        </div>
      </section>
    </div>
  );
}
