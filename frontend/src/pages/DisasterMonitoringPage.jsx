import { useMemo, useState } from "react";
import { LayoutGrid, MapPin, Plus, TableProperties, X } from "lucide-react";
import {
  StatusBadge,
  mapOperationalStatusToTone,
  mapSeverityToTone,
} from "../components/StatusBadge";
import { DataTable } from "../components/ui/DataTable";
import { FilterBar } from "../components/ui/FilterBar";

const DISASTER_TYPES = [
  "All",
  "Flood",
  "Earthquake",
  "Landslide",
  "Wildfire",
  "Industrial",
  "Cyclone",
  "Infrastructure",
];
const SEVERITY_OPTIONS = ["All", "Critical", "High", "Moderate", "Low"];
const STATUS_OPTIONS = ["All", "Active", "Monitoring", "Contained", "Resolved"];

export function DisasterMonitoringPage({
  disasters,
  onUpdateStatus,
  onAddIncident,
  onInspectOnMap,
}) {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("All");
  const [severityFilter, setSeverityFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [viewMode, setViewMode] = useState("table");
  const [selectedId, setSelectedId] = useState(disasters[0]?.id || null);
  const [modalOpen, setModalOpen] = useState(false);

  const [newTitle, setNewTitle] = useState("");
  const [newType, setNewType] = useState("Flood");
  const [newSeverity, setNewSeverity] = useState("High");
  const [newLocation, setNewLocation] = useState("");
  const [newAffected, setNewAffected] = useState("250");
  const [newSummary, setNewSummary] = useState("");

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return disasters.filter((item) => {
      const matchesQuery =
        !q ||
        item.id.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.location.toLowerCase().includes(q);
      const matchesType = typeFilter === "All" || item.type === typeFilter;
      const matchesSeverity = severityFilter === "All" || item.severity === severityFilter;
      const matchesStatus = statusFilter === "All" || item.status === statusFilter;
      return matchesQuery && matchesType && matchesSeverity && matchesStatus;
    });
  }, [disasters, search, typeFilter, severityFilter, statusFilter]);

  const selectedIncident =
    disasters.find((d) => d.id === selectedId) || filteredRows[0] || null;

  const handleReset = () => {
    setSearch("");
    setTypeFilter("All");
    setSeverityFilter("All");
    setStatusFilter("All");
  };

  const handleCreateIncident = (e) => {
    e.preventDefault();
    if (!newTitle.trim() || !newLocation.trim()) return;
    const scoreBySeverity = { Critical: 92, High: 78, Moderate: 58, Low: 32 };
    const created = {
      id: `INC-${1043 + disasters.length}`,
      title: newTitle.trim(),
      type: newType,
      severity: newSeverity,
      status: "Active",
      location: newLocation.trim(),
      lat: 19.085,
      lng: 72.875,
      reportedAt: "2026-12-18 11:55",
      affectedEstimate: Math.max(0, parseInt(newAffected, 10) || 0),
      priorityScore: scoreBySeverity[newSeverity] || 60,
      summary:
        newSummary.trim() || "Operator-logged mock incident awaiting field verification.",
    };
    onAddIncident(created);
    setSelectedId(created.id);
    setNewTitle("");
    setNewLocation("");
    setNewSummary("");
    setModalOpen(false);
  };

  const columns = [
    {
      key: "id",
      header: "Incident ID / Title",
      render: (row) => (
        <div>
          <p className="font-mono text-xs text-sky-400">{row.id}</p>
          <p className="font-medium text-white">{row.title}</p>
          <p className="text-xs text-slate-400">{row.location}</p>
        </div>
      ),
    },
    { key: "type", header: "Hazard" },
    {
      key: "severity",
      header: "Severity",
      render: (row) => (
        <StatusBadge
          tone={mapSeverityToTone(row.severity)}
          label={row.severity}
          pulse={row.severity === "Critical" && row.status === "Active"}
        />
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => (
        <StatusBadge tone={mapOperationalStatusToTone(row.status)} label={row.status} />
      ),
    },
    {
      key: "affectedEstimate",
      header: "Est. Impacted",
      render: (row) => (
        <span className="font-mono text-slate-200">
          {row.affectedEstimate.toLocaleString()}
        </span>
      ),
    },
    {
      key: "priorityScore",
      header: "Mock Triage",
      render: (row) => (
        <div className="flex items-center gap-2">
          <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full rounded-full ${
                row.priorityScore >= 85
                  ? "bg-rose-400"
                  : row.priorityScore >= 70
                    ? "bg-amber-400"
                    : "bg-sky-400"
              }`}
              style={{ width: `${row.priorityScore}%` }}
            />
          </div>
          <span className="font-mono text-xs text-slate-200">{row.priorityScore}/100</span>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <FilterBar
        searchValue={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search incident ID, title, or sector..."
        onReset={handleReset}
        filters={[
          { label: "Hazard", value: typeFilter, onChange: setTypeFilter, options: DISASTER_TYPES },
          {
            label: "Severity",
            value: severityFilter,
            onChange: setSeverityFilter,
            options: SEVERITY_OPTIONS,
          },
          {
            label: "Status",
            value: statusFilter,
            onChange: setStatusFilter,
            options: STATUS_OPTIONS,
          },
        ]}
        rightSlot={
          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("table")}
                aria-label="Table view"
                className={`rounded-md p-1.5 transition ${
                  viewMode === "table"
                    ? "bg-sky-500/20 text-sky-300"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                <TableProperties className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode("cards")}
                aria-label="Card grid view"
                className={`rounded-md p-1.5 transition ${
                  viewMode === "cards"
                    ? "bg-sky-500/20 text-sky-300"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Log Mock Incident
            </button>
          </div>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          {viewMode === "table" ? (
            <DataTable
              columns={columns}
              rows={filteredRows}
              selectedRowId={selectedIncident?.id}
              onRowClick={(row) => setSelectedId(row.id)}
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {filteredRows.map((item) => {
                const isSelected = selectedIncident?.id === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`rounded-xl border p-4 text-left transition ${
                      isSelected
                        ? "border-sky-500/50 bg-sky-500/10"
                        : "border-slate-800 glass-panel hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-mono text-xs text-sky-400">{item.id}</span>
                      <StatusBadge
                        tone={mapSeverityToTone(item.severity)}
                        label={item.severity}
                        pulse={item.severity === "Critical" && item.status === "Active"}
                      />
                    </div>
                    <h3 className="mt-2 text-sm font-semibold text-white">{item.title}</h3>
                    <p className="mt-1 text-xs text-slate-400">
                      {item.type} · {item.location}
                    </p>
                    <div className="mt-4 flex items-center justify-between">
                      <StatusBadge
                        tone={mapOperationalStatusToTone(item.status)}
                        label={item.status}
                      />
                      <span className="font-mono text-xs text-slate-300">
                        Triage {item.priorityScore}/100
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <aside className="rounded-xl border border-slate-800/90 glass-panel p-5">
          {selectedIncident ? (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-xs text-sky-400">{selectedIncident.id}</p>
                  <h2 className="mt-1 text-base font-semibold text-white">
                    {selectedIncident.title}
                  </h2>
                </div>
                <StatusBadge
                  tone={mapSeverityToTone(selectedIncident.severity)}
                  label={selectedIncident.severity}
                />
              </div>

              <p className="text-xs leading-relaxed text-slate-300">
                {selectedIncident.summary}
              </p>

              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg bg-slate-950/70 p-3">
                  <dt className="text-slate-400">Location</dt>
                  <dd className="mt-1 font-medium text-slate-100">{selectedIncident.location}</dd>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-3">
                  <dt className="text-slate-400">Reported At</dt>
                  <dd className="mt-1 font-mono text-slate-100">
                    {selectedIncident.reportedAt}
                  </dd>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-3">
                  <dt className="text-slate-400">Coordinates</dt>
                  <dd className="mt-1 font-mono text-slate-100">
                    {selectedIncident.lat.toFixed(4)}, {selectedIncident.lng.toFixed(4)}
                  </dd>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-3">
                  <dt className="text-slate-400">Mock Triage Index</dt>
                  <dd className="mt-1 font-mono text-slate-100">
                    {selectedIncident.priorityScore} / 100
                  </dd>
                </div>
              </dl>

              <div>
                <p className="text-xs font-medium text-slate-300">Quick Status Stage</p>
                <div className="mt-2 grid grid-cols-2 gap-1.5">
                  {STATUS_OPTIONS.filter((s) => s !== "All").map((st) => {
                    const active = selectedIncident.status === st;
                    return (
                      <button
                        key={st}
                        type="button"
                        onClick={() => onUpdateStatus(selectedIncident.id, st)}
                        className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                          active
                            ? "border-sky-500/50 bg-sky-500/20 text-sky-200"
                            : "border-slate-800 bg-slate-950/70 text-slate-400 hover:border-slate-700 hover:text-white"
                        }`}
                      >
                        {st}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label
                  htmlFor="incident-status-select"
                  className="block text-xs font-medium text-slate-400"
                >
                  Or select status directly
                </label>
                <select
                  id="incident-status-select"
                  value={selectedIncident.status}
                  onChange={(e) => onUpdateStatus(selectedIncident.id, e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
                >
                  {STATUS_OPTIONS.filter((s) => s !== "All").map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={() => onInspectOnMap(selectedIncident.id)}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-4 py-2 text-xs font-medium text-slate-100 transition hover:bg-slate-800"
              >
                <MapPin className="h-4 w-4 text-sky-400" aria-hidden="true" />
                Locate on Interactive Map
              </button>
            </div>
          ) : (
            <p className="text-sm text-slate-400">Select an incident row to inspect telemetry.</p>
          )}
        </aside>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl animate-slide-up">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Log Mock Incident</h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateIncident} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300">Incident Title</label>
                <input
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Flash Flood at Bridge Sector 5"
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-300">Hazard Type</label>
                  <select
                    value={newType}
                    onChange={(e) => setNewType(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                  >
                    {DISASTER_TYPES.filter((t) => t !== "All").map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300">Severity</label>
                  <select
                    value={newSeverity}
                    onChange={(e) => setNewSeverity(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                  >
                    {SEVERITY_OPTIONS.filter((s) => s !== "All").map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-300">Location</label>
                  <input
                    type="text"
                    required
                    value={newLocation}
                    onChange={(e) => setNewLocation(e.target.value)}
                    placeholder="Sector / Landmark"
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300">
                    Est. Affected
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={newAffected}
                    onChange={(e) => setNewAffected(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300">Summary</label>
                <textarea
                  rows="3"
                  value={newSummary}
                  onChange={(e) => setNewSummary(e.target.value)}
                  placeholder="Initial situational assessment..."
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
                >
                  Add Incident
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
