import { useMemo, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { CommandMap } from "../components/map/CommandMap";
import {
  StatusBadge,
  mapOperationalStatusToTone,
  mapSeverityToTone,
} from "../components/StatusBadge";
import { MOCK_SHELTERS } from "../mocks/commandCenterData";

export function InteractiveMapPage({
  disasters,
  sosRequests,
  rescueTeams,
  initialSelectedId = null,
  onNavigate,
}) {
  const [showDisasters, setShowDisasters] = useState(true);
  const [showSos, setShowSos] = useState(true);
  const [showTeams, setShowTeams] = useState(true);
  const [showShelters, setShowShelters] = useState(true);
  const [criticalOnly, setCriticalOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState(initialSelectedId || disasters[0]?.id || null);

  const mapItems = useMemo(() => {
    const combined = [];
    if (showDisasters) {
      disasters.forEach((d) => {
        if (criticalOnly && d.severity !== "Critical") return;
        combined.push({
          id: d.id,
          layerType: "disaster",
          title: d.title,
          subtitle: `${d.type} · ${d.location}`,
          badge: d.severity,
          badgeTone: mapSeverityToTone(d.severity),
          status: d.status,
          lat: d.lat,
          lng: d.lng,
          detail: d.summary,
          targetPage: "disasters",
        });
      });
    }
    if (showSos) {
      sosRequests.forEach((s) => {
        if (criticalOnly && s.urgency !== "Life-Threatening") return;
        combined.push({
          id: s.id,
          layerType: "sos",
          title: s.callerAlias,
          subtitle: `${s.needs} · ${s.peopleCount} people`,
          badge: s.urgency,
          badgeTone: mapSeverityToTone(s.urgency),
          status: s.status,
          lat: s.lat,
          lng: s.lng,
          detail: s.notes,
          targetPage: "sos",
        });
      });
    }
    if (showTeams && !criticalOnly) {
      rescueTeams.forEach((t) =>
        combined.push({
          id: t.id,
          layerType: "team",
          title: t.callsign,
          subtitle: `${t.specialty} · ${t.baseSector}`,
          badge: t.status,
          badgeTone: mapOperationalStatusToTone(t.status),
          status: `${t.membersCount} personnel`,
          lat: t.lat,
          lng: t.lng,
          detail: `Equipment: ${t.equipment.join(", ")}`,
          targetPage: "teams",
        })
      );
    }
    if (showShelters && !criticalOnly) {
      MOCK_SHELTERS.forEach((sh) =>
        combined.push({
          id: sh.id,
          layerType: "shelter",
          title: sh.name,
          subtitle: sh.sector,
          badge: `${sh.occupied}/${sh.capacity} occupied`,
          badgeTone: "success",
          status: "Open",
          lat: sh.lat,
          lng: sh.lng,
          detail: `Safe zone capacity ${sh.capacity} beds (${sh.occupied} currently occupied).`,
          targetPage: null,
        })
      );
    }

    const q = search.trim().toLowerCase();
    if (!q) return combined;
    return combined.filter(
      (item) =>
        item.id.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.subtitle.toLowerCase().includes(q)
    );
  }, [
    disasters,
    sosRequests,
    rescueTeams,
    showDisasters,
    showSos,
    showTeams,
    showShelters,
    criticalOnly,
    search,
  ]);

  const selectedItem = mapItems.find((item) => item.id === selectedId) || mapItems[0] || null;

  const layerToggles = [
    { label: "Disasters", checked: showDisasters, toggle: () => setShowDisasters((v) => !v) },
    { label: "SOS Beacons", checked: showSos, toggle: () => setShowSos((v) => !v) },
    { label: "Rescue Teams", checked: showTeams, toggle: () => setShowTeams((v) => !v) },
    { label: "Shelters", checked: showShelters, toggle: () => setShowShelters((v) => !v) },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 rounded-xl border border-slate-800/90 glass-panel p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          {layerToggles.map((layer) => (
            <button
              key={layer.label}
              type="button"
              onClick={layer.toggle}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                layer.checked
                  ? "border-sky-500/40 bg-sky-500/15 text-sky-300"
                  : "border-slate-700 bg-slate-950 text-slate-400 hover:text-slate-200"
              }`}
            >
              {layer.checked ? "✓ " : ""}
              {layer.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setCriticalOnly((v) => !v)}
            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
              criticalOnly
                ? "border-rose-500/50 bg-rose-500/15 text-rose-300"
                : "border-slate-700 bg-slate-950 text-slate-400 hover:text-slate-200"
            }`}
          >
            {criticalOnly ? "✓ Critical Focus" : "Critical Focus"}
          </button>
        </div>

        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter map markers by ID, name, or sector..."
          aria-label="Filter map markers"
          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none lg:w-72"
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <CommandMap
            items={mapItems}
            selectedId={selectedItem?.id}
            onSelectItem={(item) => setSelectedId(item.id)}
          />
        </div>

        <aside className="flex flex-col gap-4 rounded-xl border border-slate-800/90 glass-panel p-5">
          <div>
            <h2 className="text-sm font-semibold text-white">Geospatial Inspector</h2>
            {selectedItem ? (
              <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/75 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono text-xs text-sky-400">{selectedItem.id}</p>
                    <h3 className="mt-0.5 text-sm font-semibold text-white">
                      {selectedItem.title}
                    </h3>
                  </div>
                  <StatusBadge tone={selectedItem.badgeTone} label={selectedItem.badge} />
                </div>
                <p className="mt-2 text-xs text-slate-300">{selectedItem.subtitle}</p>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">{selectedItem.detail}</p>
                <div className="mt-3 flex items-center justify-between border-t border-slate-800 pt-3">
                  <span className="font-mono text-[11px] text-slate-400">
                    {selectedItem.lat.toFixed(4)}, {selectedItem.lng.toFixed(4)}
                  </span>
                  {selectedItem.targetPage && onNavigate && (
                    <button
                      type="button"
                      onClick={() => onNavigate(selectedItem.targetPage)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-sky-400 hover:text-sky-300"
                    >
                      Open Console
                      <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-400">No markers match current layer filters.</p>
            )}
          </div>

          <div className="border-t border-slate-800 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Visible Markers ({mapItems.length})
            </h3>
            <ul className="mt-3 max-h-64 space-y-2 overflow-y-auto pr-1">
              {mapItems.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full rounded-lg border px-3 py-2 text-left text-xs transition ${
                      selectedItem?.id === item.id
                        ? "border-sky-500/40 bg-sky-500/10 text-white"
                        : "border-slate-800 bg-slate-950/60 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-sky-400">{item.id}</span>
                      <span className="uppercase text-[10px] text-slate-400">
                        {item.layerType}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate font-medium">{item.title}</p>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}
