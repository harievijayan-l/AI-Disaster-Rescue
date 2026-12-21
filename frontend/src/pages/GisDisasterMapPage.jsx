import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Clock,
  Layers,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { CommandMap } from "../components/map/CommandMap";
import { StatusBadge } from "../components/StatusBadge";
import { fetchGisMapData } from "../services/coordinationService";

const PRIORITY_LEGEND = [
  { label: "Critical", color: "#ef4444" },
  { label: "High", color: "#f97316" },
  { label: "Medium", color: "#eab308" },
  { label: "Low", color: "#22c55e" },
  { label: "Rescue Teams", color: "#38bdf8" },
];

function toneForPriority(priority) {
  switch ((priority || "").toUpperCase()) {
    case "CRITICAL":
      return "critical";
    case "HIGH":
      return "high";
    case "MEDIUM":
      return "moderate";
    case "LOW":
      return "low";
    case "TEAM":
      return "info";
    default:
      return "neutral";
  }
}

function formatTimestamp(ts) {
  if (!ts) return "Not recorded";
  const date = new Date(ts);
  return Number.isNaN(date.getTime()) ? String(ts) : date.toLocaleString();
}

export function GisDisasterMapPage() {
  const { user } = useAuth();
  const [mapData, setMapData] = useState({
    disasters: [],
    sos_requests: [],
    rescue_teams: [],
    invalid_or_missing_coords_count: 0,
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const [search, setSearch] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("ALL");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showDisasters, setShowDisasters] = useState(true);
  const [showSos, setShowSos] = useState(true);
  const [showTeams, setShowTeams] = useState(true);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);

  const isCitizen = user?.role === "CITIZEN";

  const loadMapData = useCallback(
    async (silent = false) => {
      if (silent) setRefreshing(true);
      else setLoading(true);
      setError("");
      try {
        const res = await fetchGisMapData({
          priority: priorityFilter,
          category: categoryFilter,
          status: statusFilter,
          q: search,
        });
        setMapData({
          disasters: Array.isArray(res?.disasters) ? res.disasters : [],
          sos_requests: Array.isArray(res?.sos_requests) ? res.sos_requests : [],
          rescue_teams: Array.isArray(res?.rescue_teams) ? res.rescue_teams : [],
          invalid_or_missing_coords_count: Number(res?.invalid_or_missing_coords_count || 0),
        });
        setLastUpdated(new Date());
      } catch (err) {
        setError(err?.message || "Failed to load GIS disaster map data.");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [priorityFilter, categoryFilter, statusFilter, search]
  );

  useEffect(() => {
    loadMapData(false);
  }, [loadMapData]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const id = setInterval(() => {
      loadMapData(true);
    }, 30000);
    return () => clearInterval(id);
  }, [autoRefresh, loadMapData]);

  const mapItems = useMemo(() => {
    const combined = [];
    if (showDisasters) combined.push(...mapData.disasters);
    if (showSos) combined.push(...mapData.sos_requests);
    if (showTeams && !isCitizen) combined.push(...mapData.rescue_teams);

    return combined
      .filter((m) => {
        const lat = Number(m.latitude);
        const lon = Number(m.longitude);
        return Number.isFinite(lat) && Number.isFinite(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180;
      })
      .map((m) => ({
        ...m,
        lat: Number(m.latitude),
        lng: Number(m.longitude),
        layerType: m.layer_type,
        markerColor: m.marker_color,
        badge: m.priority,
      }));
  }, [mapData, showDisasters, showSos, showTeams, isCitizen]);

  useEffect(() => {
    if (!selectedItem) return;
    const updated = mapItems.find((m) => m.id === selectedItem.id && m.layer_type === selectedItem.layer_type);
    if (updated) setSelectedItem(updated);
  }, [mapItems]);

  return (
    <AuthenticatedShell
      title="Interactive GIS Disaster Map"
      subtitle="Live role-scoped view of disasters, prioritized SOS requests, and rescue unit locations (privacy-safe markers)."
    >
      <div className="space-y-4">
        <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 backdrop-blur-md">
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-5">
            <div className="relative lg:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search code, emergency type, city, or team..."
                aria-label="Search map markers"
                className="w-full rounded-lg border border-slate-700 bg-slate-950/90 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>

            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              aria-label="Filter by priority"
              className="rounded-lg border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            >
              <option value="ALL">All Priorities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>

            <input
              type="text"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              placeholder="Category (e.g. flood, medical)"
              aria-label="Filter by category"
              className="rounded-lg border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
            />

            <input
              type="text"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              placeholder="Status (e.g. ACTIVE, AVAILABLE)"
              aria-label="Filter by status"
              className="rounded-lg border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1.5 text-slate-400">
                <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                Layers:
              </span>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-slate-200">
                <input
                  type="checkbox"
                  checked={showDisasters}
                  onChange={(e) => setShowDisasters(e.target.checked)}
                  className="accent-rose-500"
                />
                Disasters ({mapData.disasters.length})
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-slate-200">
                <input
                  type="checkbox"
                  checked={showSos}
                  onChange={(e) => setShowSos(e.target.checked)}
                  className="accent-amber-500"
                />
                SOS ({mapData.sos_requests.length})
              </label>
              {!isCitizen && (
                <label className="inline-flex cursor-pointer items-center gap-1.5 text-slate-200">
                  <input
                    type="checkbox"
                    checked={showTeams}
                    onChange={(e) => setShowTeams(e.target.checked)}
                    className="accent-sky-400"
                  />
                  Teams ({mapData.rescue_teams.length})
                </label>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-slate-300">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                  className="accent-sky-400"
                />
                Auto-refresh (30s)
              </label>
              <button
                type="button"
                onClick={() => loadMapData(true)}
                disabled={refreshing || loading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 font-medium text-sky-200 transition hover:bg-sky-500/25 disabled:opacity-60"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} aria-hidden="true" />
                Refresh Map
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

        {mapData.invalid_or_missing_coords_count > 0 && (
          <div className="flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              {mapData.invalid_or_missing_coords_count} record(s) skipped due to missing or invalid
              latitude/longitude coordinates.
            </span>
          </div>
        )}

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            {loading ? (
              <div className="flex h-[520px] items-center justify-center rounded-xl border border-slate-800 bg-slate-950 text-sm text-slate-400">
                Loading live GIS coordinates...
              </div>
            ) : (
              <CommandMap
                items={mapItems}
                selectedId={selectedItem?.id || null}
                onSelectItem={setSelectedItem}
                legend={isCitizen ? PRIORITY_LEGEND.slice(0, 4) : PRIORITY_LEGEND}
                heightClass="h-[520px]"
                autoFit
              />
            )}
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                Sensitive citizen contact details (email/phone) are excluded from map markers.
              </span>
              {lastUpdated && (
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3 w-3" aria-hidden="true" />
                  Updated {lastUpdated.toLocaleTimeString()}
                </span>
              )}
            </div>
          </div>

          <div className="space-y-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 backdrop-blur-md">
            <h2 className="text-sm font-semibold text-white">Marker Details</h2>
            {!selectedItem ? (
              <div className="rounded-xl border border-dashed border-slate-700 bg-slate-950/50 p-4 text-xs text-slate-400">
                {mapItems.length === 0
                  ? "No valid geospatial markers match the current filters."
                  : "Click any marker on the map or select from the list below to inspect details."}
              </div>
            ) : (
              <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/80 p-3.5 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono text-[11px] text-sky-400">{selectedItem.code}</p>
                    <h3 className="text-sm font-semibold text-white">{selectedItem.title}</h3>
                  </div>
                  <StatusBadge tone={toneForPriority(selectedItem.priority)} label={selectedItem.priority} />
                </div>

                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 border-t border-slate-800 pt-2.5 text-[11px]">
                  <div>
                    <dt className="text-slate-400">Layer</dt>
                    <dd className="font-medium uppercase text-slate-200">{selectedItem.layer_type}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Status</dt>
                    <dd className="font-medium text-slate-200">{selectedItem.status}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Category</dt>
                    <dd className="font-medium text-slate-200">{selectedItem.category}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Timestamp</dt>
                    <dd className="font-medium text-slate-200">{formatTimestamp(selectedItem.timestamp)}</dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-slate-400">Location</dt>
                    <dd className="font-medium text-slate-200">
                      {selectedItem.location_name || "Coordinates only"} ({selectedItem.lat.toFixed(4)},{" "}
                      {selectedItem.lng.toFixed(4)})
                    </dd>
                  </div>
                </dl>

                {selectedItem.details && (
                  <div className="space-y-1 border-t border-slate-800 pt-2 text-[11px] text-slate-300">
                    {selectedItem.layer_type === "sos" && (
                      <>
                        <p>Priority Score: {selectedItem.details.priority_score}/100</p>
                        <p>People Affected: {selectedItem.details.people_count}</p>
                        <p>
                          Medical Need: {selectedItem.details.medical_assistance_needed ? "Yes" : "No"} ·
                          Trapped: {selectedItem.details.trapped_indoors ? "Yes" : "No"}
                        </p>
                        {selectedItem.details.used_fallback && (
                          <p className="text-amber-300">Rule-based fallback score applied</p>
                        )}
                      </>
                    )}
                    {selectedItem.layer_type === "disaster" && (
                      <>
                        <p>
                          Verified: {selectedItem.details.is_verified ? "Yes" : "Pending Officer Verification"}
                        </p>
                        <p>
                          Estimated Affected: {selectedItem.details.affected_population_estimate ?? 0}
                        </p>
                      </>
                    )}
                    {selectedItem.layer_type === "team" && (
                      <>
                        <p>
                          Staffing: {selectedItem.details.active_members_count}/{selectedItem.details.capacity}
                        </p>
                        <p>
                          Skills: {(selectedItem.details.skills || []).join(", ") || "None listed"}
                        </p>
                        <p>
                          Equipment: {(selectedItem.details.equipment || []).join(", ") || "None listed"}
                        </p>
                      </>
                    )}
                  </div>
                )}
              </div>
            )}

            <div className="space-y-1.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                Active Markers ({mapItems.length})
              </p>
              <div className="max-h-64 space-y-1.5 overflow-y-auto pr-1">
                {mapItems.map((item) => (
                  <button
                    key={`${item.layer_type}-${item.id}`}
                    type="button"
                    onClick={() => setSelectedItem(item)}
                    className={`flex w-full items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                      selectedItem?.id === item.id && selectedItem?.layer_type === item.layer_type
                        ? "border-sky-500/60 bg-sky-500/15 text-white"
                        : "border-slate-800 bg-slate-950/60 text-slate-300 hover:border-slate-700 hover:text-white"
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium">
                        <MapPin
                          className="mr-1 inline h-3 w-3"
                          style={{ color: item.markerColor }}
                          aria-hidden="true"
                        />
                        {item.code} · {item.title}
                      </p>
                      <p className="truncate text-[10px] text-slate-400">
                        {item.layer_type.toUpperCase()} · {item.status}
                      </p>
                    </div>
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: item.markerColor }}
                    />
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </AuthenticatedShell>
  );
}
