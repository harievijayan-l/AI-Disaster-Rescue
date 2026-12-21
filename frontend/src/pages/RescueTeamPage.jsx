import { useMemo, useState } from "react";
import { LayoutGrid, MapPin, Shield, TableProperties, Users, Wrench } from "lucide-react";
import { StatusBadge, mapOperationalStatusToTone } from "../components/StatusBadge";
import { DataTable } from "../components/ui/DataTable";
import { FilterBar } from "../components/ui/FilterBar";
import { StatCard } from "../components/ui/StatCard";

const TEAM_STATUS_OPTIONS = ["All", "Available", "Deployed", "Standby", "Maintenance"];

export function RescueTeamPage({ rescueTeams, onChangeTeamStatus, onInspectOnMap }) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [viewMode, setViewMode] = useState("table");

  const filteredTeams = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rescueTeams.filter((team) => {
      const matchesQuery =
        !q ||
        team.id.toLowerCase().includes(q) ||
        team.callsign.toLowerCase().includes(q) ||
        team.specialty.toLowerCase().includes(q) ||
        team.baseSector.toLowerCase().includes(q);
      const matchesStatus = statusFilter === "All" || team.status === statusFilter;
      return matchesQuery && matchesStatus;
    });
  }, [rescueTeams, search, statusFilter]);

  const availableCount = rescueTeams.filter((t) => t.status === "Available").length;
  const deployedCount = rescueTeams.filter((t) => t.status === "Deployed").length;
  const totalPersonnel = rescueTeams.reduce((sum, t) => sum + t.membersCount, 0);

  const columns = [
    {
      key: "callsign",
      header: "Unit Callsign",
      render: (row) => (
        <div>
          <p className="font-mono text-xs text-sky-400">{row.id}</p>
          <p className="font-medium text-white">{row.callsign}</p>
          <p className="text-xs text-slate-400">{row.specialty}</p>
        </div>
      ),
    },
    {
      key: "baseSector",
      header: "Staging Base",
      render: (row) => (
        <div>
          <p className="text-slate-200">{row.baseSector}</p>
          <p className="font-mono text-[11px] text-slate-400">
            {row.lat.toFixed(3)}, {row.lng.toFixed(3)}
          </p>
        </div>
      ),
    },
    {
      key: "membersCount",
      header: "Personnel",
      render: (row) => <span className="font-mono text-slate-200">{row.membersCount}</span>,
    },
    {
      key: "equipment",
      header: "Key Equipment",
      render: (row) => (
        <div className="flex flex-wrap gap-1">
          {row.equipment.map((eq) => (
            <span
              key={eq}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-300"
            >
              {eq}
            </span>
          ))}
        </div>
      ),
    },
    {
      key: "status",
      header: "Readiness",
      render: (row) => (
        <div>
          <StatusBadge
            tone={mapOperationalStatusToTone(row.status)}
            label={row.status}
            pulse={row.status === "Deployed"}
          />
          {row.assignedIncidentId && (
            <p className="mt-1 font-mono text-[11px] text-sky-400">
              Assigned: {row.assignedIncidentId}
            </p>
          )}
        </div>
      ),
    },
    {
      key: "updateStatus",
      header: "Controls",
      render: (row) => (
        <div className="flex items-center gap-2">
          <select
            aria-label={`Change status for ${row.callsign}`}
            value={row.status}
            onChange={(e) => onChangeTeamStatus(row.id, e.target.value)}
            className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          >
            {TEAM_STATUS_OPTIONS.filter((s) => s !== "All").map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
          {onInspectOnMap && (
            <button
              type="button"
              onClick={() => onInspectOnMap(row.id)}
              aria-label={`Locate ${row.callsign} on map`}
              className="rounded-md border border-slate-700 bg-slate-900 p-1.5 text-sky-400 transition hover:bg-slate-800"
            >
              <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard
          title="Available Units"
          value={availableCount}
          subtitle="Ready for immediate dispatch"
          icon={Shield}
          accent="emerald"
        />
        <StatCard
          title="Deployed Units"
          value={deployedCount}
          subtitle="Actively assigned to SOS / incidents"
          icon={Users}
          accent="sky"
        />
        <StatCard
          title="Total Field Personnel"
          value={totalPersonnel}
          subtitle={`Across ${rescueTeams.length} specialized rescue units`}
          icon={Wrench}
          accent="amber"
        />
      </section>

      <FilterBar
        searchValue={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search unit callsign, specialty, or staging sector..."
        onReset={() => {
          setSearch("");
          setStatusFilter("All");
        }}
        filters={[
          {
            label: "Readiness",
            value: statusFilter,
            onChange: setStatusFilter,
            options: TEAM_STATUS_OPTIONS,
          },
        ]}
        rightSlot={
          <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5">
            <button
              type="button"
              onClick={() => setViewMode("table")}
              aria-label="Team table view"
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
              aria-label="Team cards view"
              className={`rounded-md p-1.5 transition ${
                viewMode === "cards"
                  ? "bg-sky-500/20 text-sky-300"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
          </div>
        }
      />

      {viewMode === "table" ? (
        <DataTable columns={columns} rows={filteredTeams} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filteredTeams.map((team) => (
            <article
              key={team.id}
              className="flex flex-col justify-between rounded-xl border border-slate-800/90 glass-panel p-5"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono text-xs text-sky-400">{team.id}</p>
                    <h3 className="text-base font-semibold text-white">{team.callsign}</h3>
                  </div>
                  <StatusBadge
                    tone={mapOperationalStatusToTone(team.status)}
                    label={team.status}
                    pulse={team.status === "Deployed"}
                  />
                </div>
                <p className="mt-1 text-xs text-slate-400">{team.specialty}</p>
                <p className="mt-3 text-xs text-slate-300">
                  Base: <span className="text-white">{team.baseSector}</span> ·{" "}
                  <span className="font-mono">{team.membersCount}</span> personnel
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {team.equipment.map((eq) => (
                    <span
                      key={eq}
                      className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-300"
                    >
                      {eq}
                    </span>
                  ))}
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-800 pt-3">
                <select
                  aria-label={`Change status for ${team.callsign}`}
                  value={team.status}
                  onChange={(e) => onChangeTeamStatus(team.id, e.target.value)}
                  className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
                >
                  {TEAM_STATUS_OPTIONS.filter((s) => s !== "All").map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
                {onInspectOnMap && (
                  <button
                    type="button"
                    onClick={() => onInspectOnMap(team.id)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-medium text-sky-300 hover:bg-slate-800"
                  >
                    <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                    Map
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
