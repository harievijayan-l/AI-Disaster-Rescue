import { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, PlusCircle, RadioTower } from "lucide-react";
import {
  StatusBadge,
  mapOperationalStatusToTone,
  mapSeverityToTone,
} from "../components/StatusBadge";
import { DataTable } from "../components/ui/DataTable";
import { FilterBar } from "../components/ui/FilterBar";
import { StatCard } from "../components/ui/StatCard";

const URGENCY_OPTIONS = ["All", "Life-Threatening", "Urgent", "Standard"];
const SOS_STATUS_OPTIONS = ["All", "Pending", "Acknowledged", "Dispatched", "Resolved"];
const STAGE_ORDER = ["Pending", "Acknowledged", "Dispatched", "Resolved"];

export function EmergencySosPage({
  sosRequests,
  rescueTeams,
  onAcknowledgeSos,
  onDispatchTeam,
  onResolveSos,
  onSimulateIncomingSos,
}) {
  const [search, setSearch] = useState("");
  const [urgencyFilter, setUrgencyFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [selectedTeamMap, setSelectedTeamMap] = useState({});

  const availableTeams = rescueTeams.filter(
    (team) => team.status === "Available" || team.status === "Standby"
  );

  const filteredSos = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sosRequests.filter((sos) => {
      const matchesQuery =
        !q ||
        sos.id.toLowerCase().includes(q) ||
        sos.callerAlias.toLowerCase().includes(q) ||
        sos.location.toLowerCase().includes(q) ||
        sos.needs.toLowerCase().includes(q);
      const matchesUrgency = urgencyFilter === "All" || sos.urgency === urgencyFilter;
      const matchesStatus = statusFilter === "All" || sos.status === statusFilter;
      return matchesQuery && matchesUrgency && matchesStatus;
    });
  }, [sosRequests, search, urgencyFilter, statusFilter]);

  const pendingCount = sosRequests.filter((s) => s.status === "Pending").length;
  const dispatchedCount = sosRequests.filter((s) => s.status === "Dispatched").length;
  const resolvedCount = sosRequests.filter((s) => s.status === "Resolved").length;

  const getTeamCallsign = (teamId) => {
    if (!teamId) return "Unassigned";
    return rescueTeams.find((t) => t.id === teamId)?.callsign || teamId;
  };

  const columns = [
    {
      key: "id",
      header: "SOS Beacon",
      render: (row) => (
        <div className="max-w-xs">
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs text-amber-400">{row.id}</span>
            <span className="font-mono text-[10px] text-slate-500">{row.receivedAt}</span>
          </div>
          <p className="font-medium text-white">{row.callerAlias}</p>
          <p className="text-xs text-slate-400">{row.location}</p>
          <p className="mt-1 text-[11px] text-slate-400 line-clamp-2">{row.notes}</p>
        </div>
      ),
    },
    {
      key: "urgency",
      header: "Urgency",
      render: (row) => (
        <StatusBadge
          tone={mapSeverityToTone(row.urgency)}
          label={row.urgency}
          pulse={row.status === "Pending"}
        />
      ),
    },
    {
      key: "needs",
      header: "Needs / Count",
      render: (row) => (
        <div>
          <p className="font-medium text-slate-100">{row.needs}</p>
          <p className="text-xs text-slate-400">{row.peopleCount} people</p>
        </div>
      ),
    },
    {
      key: "status",
      header: "Workflow Stage",
      render: (row) => {
        const stageIdx = STAGE_ORDER.indexOf(row.status);
        return (
          <div className="min-w-[140px]">
            <StatusBadge tone={mapOperationalStatusToTone(row.status)} label={row.status} />
            <div className="mt-2 flex items-center gap-1" aria-hidden="true">
              {STAGE_ORDER.map((stage, idx) => (
                <span
                  key={stage}
                  className={`h-1 flex-1 rounded-full ${
                    idx <= stageIdx
                      ? row.status === "Resolved"
                        ? "bg-emerald-400"
                        : "bg-sky-400"
                      : "bg-slate-800"
                  }`}
                />
              ))}
            </div>
            <p className="mt-1 text-[11px] text-slate-400">
              Unit: {getTeamCallsign(row.assignedTeamId)}
            </p>
          </div>
        );
      },
    },
    {
      key: "actions",
      header: "Dispatch Action",
      render: (row) => {
        if (row.status === "Resolved") {
          return <span className="text-xs font-medium text-emerald-400">Mission Closed</span>;
        }
        const chosenTeamId = selectedTeamMap[row.id] || availableTeams[0]?.id || "";
        return (
          <div className="flex flex-wrap items-center gap-2">
            {row.status === "Pending" && (
              <button
                type="button"
                onClick={() => onAcknowledgeSos(row.id)}
                className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-100 transition hover:bg-slate-700"
              >
                Acknowledge
              </button>
            )}

            {row.status !== "Dispatched" && availableTeams.length > 0 && (
              <>
                <select
                  aria-label={`Select rescue team for ${row.id}`}
                  value={chosenTeamId}
                  onChange={(e) =>
                    setSelectedTeamMap((prev) => ({ ...prev, [row.id]: e.target.value }))
                  }
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                >
                  {availableTeams.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.callsign}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => onDispatchTeam(row.id, chosenTeamId)}
                  className="rounded-md bg-sky-500 px-2.5 py-1 text-xs font-semibold text-slate-950 transition hover:bg-sky-400"
                >
                  Dispatch
                </button>
              </>
            )}

            {row.status === "Dispatched" && (
              <button
                type="button"
                onClick={() => onResolveSos(row.id)}
                className="rounded-md bg-emerald-500/20 px-2.5 py-1 text-xs font-medium text-emerald-300 ring-1 ring-emerald-500/40 transition hover:bg-emerald-500/30"
              >
                Mark Resolved
              </button>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard
          title="Unacknowledged SOS"
          value={pendingCount}
          subtitle="Awaiting coordinator review"
          icon={AlertTriangle}
          accent="rose"
        />
        <StatCard
          title="Active Dispatches"
          value={dispatchedCount}
          subtitle="Rescue teams en route or on scene"
          icon={RadioTower}
          accent="sky"
        />
        <StatCard
          title="Resolved Requests"
          value={resolvedCount}
          subtitle={`${availableTeams.length} teams ready for next assignment`}
          icon={CheckCircle2}
          accent="emerald"
        />
      </section>

      <FilterBar
        searchValue={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search SOS ID, sector, or assistance needed..."
        onReset={() => {
          setSearch("");
          setUrgencyFilter("All");
          setStatusFilter("All");
        }}
        filters={[
          {
            label: "Urgency",
            value: urgencyFilter,
            onChange: setUrgencyFilter,
            options: URGENCY_OPTIONS,
          },
          {
            label: "Status",
            value: statusFilter,
            onChange: setStatusFilter,
            options: SOS_STATUS_OPTIONS,
          },
        ]}
        rightSlot={
          onSimulateIncomingSos && (
            <button
              type="button"
              onClick={onSimulateIncomingSos}
              className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/20 px-3.5 py-2 text-xs font-semibold text-amber-200 ring-1 ring-amber-500/40 transition hover:bg-amber-500/30"
            >
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              Simulate Incoming SOS
            </button>
          )
        }
      />

      <DataTable columns={columns} rows={filteredSos} />
    </div>
  );
}
