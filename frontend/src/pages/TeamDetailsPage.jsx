import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, History, MapPin, Save } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { CommandMap } from "../components/map/CommandMap";
import { mapOperationalStatusToTone, StatusBadge } from "../components/StatusBadge";
import {
  fetchRescueTeamById,
  fetchTeamHistory,
  updateTeamAvailability,
  updateTeamLocation,
} from "../services/coordinationService";

const TEAM_STATUSES = ["AVAILABLE", "DEPLOYED", "OFF_DUTY", "MAINTENANCE"];

export function TeamDetailsPage() {
  const { teamId } = useParams();
  const { user } = useAuth();

  const [team, setTeam] = useState(null);
  const [history, setHistory] = useState({ assignments: [], status_history: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [statusValue, setStatusValue] = useState("AVAILABLE");
  const [statusReason, setStatusReason] = useState("");
  const [savingLoc, setSavingLoc] = useState(false);
  const [savingStatus, setSavingStatus] = useState(false);

  const loadTeam = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchRescueTeamById(teamId);
      setTeam(data);
      setLat(data.current_latitude ?? data.base_location?.latitude ?? "");
      setLon(data.current_longitude ?? data.base_location?.longitude ?? "");
      setStatusValue(data.status);
      try {
        const hist = await fetchTeamHistory(teamId);
        setHistory({
          assignments: Array.isArray(hist?.assignments) ? hist.assignments : [],
          status_history: Array.isArray(hist?.status_history) ? hist.status_history : [],
        });
      } catch {
        setHistory({ assignments: [], status_history: [] });
      }
    } catch (err) {
      setError(err?.message || "Failed to load rescue team details.");
    } finally {
      setLoading(false);
    }
  }, [teamId]);

  useEffect(() => {
    loadTeam();
  }, [loadTeam]);

  const canEdit =
    user?.role === "ADMIN" ||
    user?.role === "OFFICER" ||
    (user?.role === "RESCUE_MEMBER" && team?.leader_id === user?.id);

  const handleSaveLocation = async (evt) => {
    evt.preventDefault();
    setError("");
    setNotice("");
    const fLat = Number(lat);
    const fLon = Number(lon);
    if (!Number.isFinite(fLat) || fLat < -90 || fLat > 90) {
      setError("Latitude must be between -90 and 90.");
      return;
    }
    if (!Number.isFinite(fLon) || fLon < -180 || fLon > 180) {
      setError("Longitude must be between -180 and 180.");
      return;
    }
    setSavingLoc(true);
    try {
      const updated = await updateTeamLocation(teamId, { latitude: fLat, longitude: fLon });
      setTeam(updated);
      setNotice("Live team GPS coordinates updated.");
    } catch (err) {
      setError(err?.message || "Failed to update team location.");
    } finally {
      setSavingLoc(false);
    }
  };

  const handleSaveAvailability = async (evt) => {
    evt.preventDefault();
    setError("");
    setNotice("");
    setSavingStatus(true);
    try {
      const updated = await updateTeamAvailability(teamId, {
        status: statusValue,
        reason: statusReason.trim() || undefined,
      });
      setTeam(updated);
      setStatusReason("");
      setNotice(`Availability updated to ${updated.status}.`);
      await loadTeam();
    } catch (err) {
      setError(err?.message || "Failed to update team availability.");
    } finally {
      setSavingStatus(false);
    }
  };

  const mapLat = team?.current_latitude ?? team?.base_location?.latitude;
  const mapLon = team?.current_longitude ?? team?.base_location?.longitude;
  const hasCoords =
    mapLat !== null &&
    mapLat !== undefined &&
    mapLon !== null &&
    mapLon !== undefined &&
    Number.isFinite(Number(mapLat)) &&
    Number.isFinite(Number(mapLon));

  const mapItems = hasCoords
    ? [
        {
          id: team.id,
          code: team.team_code,
          title: team.name,
          lat: Number(mapLat),
          lng: Number(mapLon),
          layerType: "team",
          markerColor: team.is_active ? "#38bdf8" : "#64748b",
        },
      ]
    : [];

  return (
    <AuthenticatedShell
      title={team ? `${team.team_code} · ${team.name}` : "Team Details"}
      subtitle="Full unit profile, skills, equipment, live coordinates, availability controls, and mission history."
    >
      <div className="space-y-4">
        <Link
          to="/teams"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-sky-300 hover:text-sky-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to Rescue Teams
        </Link>

        {notice && (
          <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
            {notice}
          </div>
        )}
        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {loading || !team ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-8 text-center text-sm text-slate-400">
            {loading ? "Loading team details..." : "Team not found."}
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="space-y-4 lg:col-span-2">
              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-mono text-sky-400">{team.team_code}</p>
                    <h2 className="text-lg font-semibold text-white">{team.name}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge tone={mapOperationalStatusToTone(team.status)} label={team.status} />
                    <StatusBadge
                      tone={team.is_active ? "success" : "neutral"}
                      label={team.is_active ? "ACTIVE" : "INACTIVE"}
                    />
                  </div>
                </div>

                <dl className="mt-4 grid gap-3 sm:grid-cols-3">
                  <div>
                    <dt className="text-slate-400">Specialization</dt>
                    <dd className="font-medium text-slate-100">{team.specialization}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Staffing / Capacity</dt>
                    <dd className="font-medium text-slate-100">
                      {team.active_members_count} / {team.capacity}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Vehicle</dt>
                    <dd className="font-medium text-slate-100">{team.vehicle_type || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Radio Channel</dt>
                    <dd className="font-medium text-slate-100">{team.contact_radio_channel || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Contact Phone</dt>
                    <dd className="font-medium text-slate-100">{team.contact_phone || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Base Location</dt>
                    <dd className="font-medium text-slate-100">
                      {team.base_location ? `${team.base_location.name}, ${team.base_location.city}` : "Mobile Unit"}
                    </dd>
                  </div>
                </dl>

                <div className="mt-4 grid gap-3 border-t border-slate-800 pt-3 sm:grid-cols-2">
                  <div>
                    <p className="mb-1.5 text-slate-400">Skills & Capabilities</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(team.skills || []).length === 0 ? (
                        <span className="text-slate-500">None listed</span>
                      ) : (
                        team.skills.map((s) => (
                          <span
                            key={s}
                            className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] text-sky-200"
                          >
                            {s}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                  <div>
                    <p className="mb-1.5 text-slate-400">Available Equipment</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(team.equipment || []).length === 0 ? (
                        <span className="text-slate-500">None listed</span>
                      ) : (
                        team.equipment.map((eq) => (
                          <span
                            key={eq}
                            className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-200"
                          >
                            {eq}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {hasCoords ? (
                <CommandMap
                  items={mapItems}
                  selectedId={team.id}
                  legend={[{ label: "Rescue Unit Position", color: "#38bdf8" }]}
                  heightClass="h-[300px]"
                  autoFit
                />
              ) : (
                <div className="rounded-xl border border-dashed border-slate-700 bg-slate-950/60 p-6 text-center text-xs text-slate-400">
                  No valid GPS coordinates recorded for this team yet.
                </div>
              )}

              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-5 text-xs">
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                  <History className="h-4 w-4 text-sky-400" aria-hidden="true" />
                  Assignment History ({history.assignments.length})
                </h3>
                {history.assignments.length === 0 ? (
                  <p className="text-slate-400">No assignments recorded for this unit yet.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left">
                      <thead className="border-b border-slate-800 text-[11px] text-slate-400">
                        <tr>
                          <th className="py-2 pr-3">Mission</th>
                          <th className="py-2 pr-3">Status</th>
                          <th className="py-2 pr-3">Rescued</th>
                          <th className="py-2">Dispatched</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {history.assignments.map((a) => (
                          <tr key={a.id} className="text-slate-200">
                            <td className="py-2 pr-3 font-mono text-sky-300">{a.assignment_code}</td>
                            <td className="py-2 pr-3">{a.status}</td>
                            <td className="py-2 pr-3">{a.people_rescued}</td>
                            <td className="py-2 text-slate-400">
                              {new Date(a.dispatched_at).toLocaleString()}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-4">
              <form
                onSubmit={handleSaveLocation}
                className="space-y-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs"
              >
                <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                  <MapPin className="h-4 w-4 text-sky-400" aria-hidden="true" />
                  Update Live Location
                </h3>
                <label className="block space-y-1">
                  <span className="text-slate-400">Latitude (-90 to 90)</span>
                  <input
                    required
                    type="number"
                    step="any"
                    disabled={!canEdit}
                    value={lat}
                    onChange={(e) => setLat(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 disabled:opacity-60"
                  />
                </label>
                <label className="block space-y-1">
                  <span className="text-slate-400">Longitude (-180 to 180)</span>
                  <input
                    required
                    type="number"
                    step="any"
                    disabled={!canEdit}
                    value={lon}
                    onChange={(e) => setLon(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 disabled:opacity-60"
                  />
                </label>
                {canEdit && (
                  <button
                    type="submit"
                    disabled={savingLoc}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-60"
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    {savingLoc ? "Updating..." : "Save GPS Location"}
                  </button>
                )}
              </form>

              <form
                onSubmit={handleSaveAvailability}
                className="space-y-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs"
              >
                <h3 className="text-sm font-semibold text-white">Availability Status</h3>
                <select
                  disabled={!canEdit}
                  value={statusValue}
                  onChange={(e) => setStatusValue(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 disabled:opacity-60"
                >
                  {TEAM_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
                <input
                  disabled={!canEdit}
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder="Optional reason for audit log"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 disabled:opacity-60"
                />
                {canEdit && (
                  <button
                    type="submit"
                    disabled={savingStatus}
                    className="w-full rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-2 font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-60"
                  >
                    {savingStatus ? "Updating..." : "Update Availability"}
                  </button>
                )}
              </form>

              <div className="rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 text-xs">
                <h3 className="mb-2 text-sm font-semibold text-white">Status Audit Log</h3>
                {history.status_history.length === 0 ? (
                  <p className="text-slate-400">No status changes logged.</p>
                ) : (
                  <ul className="max-h-60 space-y-2 overflow-y-auto pr-1">
                    {history.status_history.map((entry) => (
                      <li key={entry.id} className="rounded-lg border border-slate-800 bg-slate-950/60 p-2">
                        <p className="font-medium text-slate-200">
                          {entry.previous_status || "NEW"} → {entry.new_status}
                        </p>
                        <p className="text-[11px] text-slate-400">{entry.change_reason}</p>
                        <p className="mt-0.5 text-[10px] text-slate-500">
                          {new Date(entry.created_at).toLocaleString()}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </AuthenticatedShell>
  );
}
