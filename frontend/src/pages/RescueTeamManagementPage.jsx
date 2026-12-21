import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Edit3,
  ExternalLink,
  Plus,
  Power,
  RefreshCw,
  Search,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { mapOperationalStatusToTone, StatusBadge } from "../components/StatusBadge";
import {
  createRescueTeam,
  fetchRescueTeams,
  fetchTeamLeaders,
  updateRescueTeam,
  updateTeamAvailability,
} from "../services/coordinationService";

const SPECIALIZATIONS = [
  "SEARCH_AND_RESCUE",
  "MEDICAL",
  "FIRE_SUPPRESSION",
  "WATER_RESCUE",
  "LOGISTICS",
  "AIR_SUPPORT",
];

const TEAM_STATUSES = ["AVAILABLE", "DEPLOYED", "OFF_DUTY", "MAINTENANCE"];

const EMPTY_FORM = {
  team_code: "",
  name: "",
  specialization: "SEARCH_AND_RESCUE",
  status: "AVAILABLE",
  leader_id: "",
  capacity: 6,
  active_members_count: 1,
  vehicle_type: "",
  contact_radio_channel: "",
  contact_phone: "",
  skills_text: "",
  equipment_text: "",
  current_latitude: "",
  current_longitude: "",
};

function parseTags(raw) {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function RescueTeamManagementPage() {
  const { user } = useAuth();
  const canManage = user?.role === "ADMIN" || user?.role === "OFFICER";

  const [teams, setTeams] = useState([]);
  const [leaders, setLeaders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [statusFilter, setStatusFilter] = useState("ALL");
  const [specFilter, setSpecFilter] = useState("ALL");
  const [search, setSearch] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTeam, setEditingTeam] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const teamList = await fetchRescueTeams({
        status: statusFilter,
        specialization: specFilter,
        mineOnly: !canManage,
      });
      setTeams(Array.isArray(teamList) ? teamList : []);
      if (canManage) {
        const leaderList = await fetchTeamLeaders();
        setLeaders(Array.isArray(leaderList) ? leaderList : []);
      }
    } catch (err) {
      setError(err?.message || "Failed to load rescue teams.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, specFilter, canManage]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredTeams = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return teams;
    return teams.filter((t) =>
      `${t.team_code} ${t.name} ${t.specialization} ${(t.skills || []).join(" ")} ${(t.equipment || []).join(" ")}`
        .toLowerCase()
        .includes(q)
    );
  }, [teams, search]);

  const openCreateModal = () => {
    setEditingTeam(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setModalOpen(true);
  };

  const openEditModal = (team) => {
    setEditingTeam(team);
    setForm({
      team_code: team.team_code,
      name: team.name,
      specialization: team.specialization,
      status: team.status,
      leader_id: team.leader_id || "",
      capacity: team.capacity,
      active_members_count: team.active_members_count,
      vehicle_type: team.vehicle_type || "",
      contact_radio_channel: team.contact_radio_channel || "",
      contact_phone: team.contact_phone || "",
      skills_text: (team.skills || []).join(", "),
      equipment_text: (team.equipment || []).join(", "),
      current_latitude: team.current_latitude ?? "",
      current_longitude: team.current_longitude ?? "",
    });
    setFormError("");
    setModalOpen(true);
  };

  const handleSubmit = async (evt) => {
    evt.preventDefault();
    setFormError("");
    setNotice("");

    const capacity = Number(form.capacity);
    const activeMembers = Number(form.active_members_count);
    if (!Number.isFinite(capacity) || capacity < 1) {
      setFormError("Capacity must be at least 1.");
      return;
    }
    if (!Number.isFinite(activeMembers) || activeMembers < 0 || activeMembers > capacity) {
      setFormError("Active members count must be between 0 and team capacity.");
      return;
    }

    const latRaw = String(form.current_latitude).trim();
    const lonRaw = String(form.current_longitude).trim();
    if ((latRaw === "") !== (lonRaw === "")) {
      setFormError("Provide both latitude and longitude together.");
      return;
    }

    let latVal;
    let lonVal;
    if (latRaw !== "") {
      latVal = Number(latRaw);
      lonVal = Number(lonRaw);
      if (!Number.isFinite(latVal) || latVal < -90 || latVal > 90) {
        setFormError("Latitude must be between -90 and 90.");
        return;
      }
      if (!Number.isFinite(lonVal) || lonVal < -180 || lonVal > 180) {
        setFormError("Longitude must be between -180 and 180.");
        return;
      }
    }

    setSaving(true);
    try {
      const common = {
        name: form.name.trim(),
        specialization: form.specialization,
        status: form.status,
        leader_id: form.leader_id || null,
        capacity,
        active_members_count: activeMembers,
        vehicle_type: form.vehicle_type.trim() || null,
        contact_radio_channel: form.contact_radio_channel.trim() || null,
        contact_phone: form.contact_phone.trim() || null,
        skills: parseTags(form.skills_text),
        equipment: parseTags(form.equipment_text),
      };

      if (editingTeam) {
        await updateRescueTeam(editingTeam.id, common);
        setNotice(`Updated team ${editingTeam.team_code}.`);
      } else {
        await createRescueTeam({
          ...common,
          team_code: form.team_code.trim().toUpperCase(),
          current_latitude: latVal ?? null,
          current_longitude: lonVal ?? null,
        });
        setNotice(`Registered rescue team ${form.team_code.trim().toUpperCase()}.`);
      }
      setModalOpen(false);
      await loadData();
    } catch (err) {
      setFormError(err?.message || "Could not save rescue team.");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (team) => {
    setError("");
    setNotice("");
    try {
      await updateRescueTeam(team.id, {
        is_active: !team.is_active,
        reason: team.is_active ? "Deactivated from team console" : "Reactivated from team console",
      });
      setNotice(`${team.team_code} ${team.is_active ? "deactivated" : "reactivated"}.`);
      await loadData();
    } catch (err) {
      setError(err?.message || "Failed to update team active state.");
    }
  };

  const handleQuickStatus = async (team, nextStatus) => {
    setError("");
    setNotice("");
    try {
      await updateTeamAvailability(team.id, {
        status: nextStatus,
        reason: `Availability changed to ${nextStatus}`,
      });
      setNotice(`${team.team_code} availability set to ${nextStatus}.`);
      await loadData();
    } catch (err) {
      setError(err?.message || "Failed to update team availability.");
    }
  };

  return (
    <AuthenticatedShell
      title="Rescue Team Management"
      subtitle="Manage field units, skills, equipment, availability, activation status, and leader assignments."
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4">
          <div className="flex flex-1 flex-wrap items-center gap-2.5">
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search code, name, skill, or equipment..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950/90 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter teams by status"
              className="rounded-lg border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs text-slate-100"
            >
              <option value="ALL">All Statuses</option>
              {TEAM_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
            <select
              value={specFilter}
              onChange={(e) => setSpecFilter(e.target.value)}
              aria-label="Filter teams by specialization"
              className="rounded-lg border border-slate-700 bg-slate-950/90 px-3 py-2 text-xs text-slate-100"
            >
              <option value="ALL">All Specializations</option>
              {SPECIALIZATIONS.map((sp) => (
                <option key={sp} value={sp}>
                  {sp}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadData}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
            {canManage && (
              <button
                type="button"
                onClick={openCreateModal}
                className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add Rescue Team
              </button>
            )}
          </div>
        </div>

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

        <div className="overflow-x-auto rounded-2xl border border-slate-800/90 bg-slate-900/75">
          {loading ? (
            <div className="p-8 text-center text-sm text-slate-400">Loading rescue teams...</div>
          ) : filteredTeams.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-400">
              <Users className="mx-auto mb-2 h-6 w-6 text-slate-500" aria-hidden="true" />
              No rescue teams found matching your filters.
            </div>
          ) : (
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-950/60 text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3">Unit</th>
                  <th className="px-4 py-3">Specialization</th>
                  <th className="px-4 py-3">Availability</th>
                  <th className="px-4 py-3">Capacity</th>
                  <th className="px-4 py-3">Skills / Equipment</th>
                  <th className="px-4 py-3">State</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filteredTeams.map((team) => (
                  <tr key={team.id} className="text-slate-200 hover:bg-slate-800/40">
                    <td className="px-4 py-3">
                      <p className="font-mono text-[11px] text-sky-400">{team.team_code}</p>
                      <p className="font-semibold text-white">{team.name}</p>
                      <p className="text-[11px] text-slate-400">
                        {team.contact_phone || team.contact_radio_channel || "No contact listed"}
                      </p>
                    </td>
                    <td className="px-4 py-3">{team.specialization}</td>
                    <td className="px-4 py-3">
                      {canManage ? (
                        <select
                          aria-label={`Availability for ${team.team_code}`}
                          value={team.status}
                          onChange={(e) => handleQuickStatus(team, e.target.value)}
                          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-100"
                        >
                          {TEAM_STATUSES.map((st) => (
                            <option key={st} value={st}>
                              {st}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <StatusBadge tone={mapOperationalStatusToTone(team.status)} label={team.status} />
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {team.active_members_count}/{team.capacity}
                    </td>
                    <td className="max-w-[220px] px-4 py-3 text-[11px] text-slate-300">
                      <p className="truncate">Skills: {(team.skills || []).join(", ") || "—"}</p>
                      <p className="truncate text-slate-400">
                        Equip: {(team.equipment || []).join(", ") || "—"}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        tone={team.is_active ? "success" : "neutral"}
                        label={team.is_active ? "ACTIVE" : "INACTIVE"}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          to={`/teams/${team.id}`}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-[11px] text-sky-300 hover:bg-slate-800"
                        >
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          Details
                        </Link>
                        {canManage && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEditModal(team)}
                              aria-label={`Edit ${team.team_code}`}
                              className="rounded-md border border-slate-700 bg-slate-950 p-1.5 text-slate-300 hover:text-white"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleToggleActive(team)}
                              aria-label={`${team.is_active ? "Deactivate" : "Activate"} ${team.team_code}`}
                              className="rounded-md border border-slate-700 bg-slate-950 p-1.5 text-slate-300 hover:text-amber-300"
                            >
                              <Power className="h-3.5 w-3.5" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-5 text-xs shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">
                {editingTeam ? `Edit Team ${editingTeam.team_code}` : "Register Rescue Team"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {formError && (
              <div className="mb-3 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-rose-200">
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmit} className="grid gap-3 sm:grid-cols-2">
              <label className="space-y-1">
                <span className="text-slate-300">Team Code *</span>
                <input
                  required
                  disabled={Boolean(editingTeam)}
                  value={form.team_code}
                  onChange={(e) => setForm({ ...form, team_code: e.target.value })}
                  placeholder="TEAM-WATER-01"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 disabled:opacity-60"
                />
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Team Name *</span>
                <input
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="Harbor Swift Water Unit"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Specialization</span>
                <select
                  value={form.specialization}
                  onChange={(e) => setForm({ ...form, specialization: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  {SPECIALIZATIONS.map((sp) => (
                    <option key={sp} value={sp}>
                      {sp}
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Team Leader</span>
                <select
                  value={form.leader_id}
                  onChange={(e) => setForm({ ...form, leader_id: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                >
                  <option value="">Unassigned</option>
                  {leaders.map((leader) => (
                    <option key={leader.id} value={leader.id}>
                      {leader.full_name} ({leader.email})
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Capacity *</span>
                <input
                  required
                  type="number"
                  min={1}
                  max={500}
                  value={form.capacity}
                  onChange={(e) => setForm({ ...form, capacity: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Active Members *</span>
                <input
                  required
                  type="number"
                  min={0}
                  max={500}
                  value={form.active_members_count}
                  onChange={(e) => setForm({ ...form, active_members_count: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Contact Phone</span>
                <input
                  value={form.contact_phone}
                  onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
                  placeholder="+1-555-0100"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1">
                <span className="text-slate-300">Radio Channel</span>
                <input
                  value={form.contact_radio_channel}
                  onChange={(e) => setForm({ ...form, contact_radio_channel: e.target.value })}
                  placeholder="CH-04"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1 sm:col-span-2">
                <span className="text-slate-300">Vehicle Type</span>
                <input
                  value={form.vehicle_type}
                  onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}
                  placeholder="Inflatable Zodiac Boat / Rescue Truck"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1 sm:col-span-2">
                <span className="text-slate-300">Skills (comma-separated)</span>
                <input
                  value={form.skills_text}
                  onChange={(e) => setForm({ ...form, skills_text: e.target.value })}
                  placeholder="swift water, triage, rope rescue"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              <label className="space-y-1 sm:col-span-2">
                <span className="text-slate-300">Equipment (comma-separated)</span>
                <input
                  value={form.equipment_text}
                  onChange={(e) => setForm({ ...form, equipment_text: e.target.value })}
                  placeholder="zodiac boat, lifejackets, oxygen tank, thermal camera"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                />
              </label>

              {!editingTeam && (
                <>
                  <label className="space-y-1">
                    <span className="text-slate-300">Initial Latitude (optional)</span>
                    <input
                      type="number"
                      step="any"
                      value={form.current_latitude}
                      onChange={(e) => setForm({ ...form, current_latitude: e.target.value })}
                      placeholder="19.0760"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="text-slate-300">Initial Longitude (optional)</span>
                    <input
                      type="number"
                      step="any"
                      value={form.current_longitude}
                      onChange={(e) => setForm({ ...form, current_longitude: e.target.value })}
                      placeholder="72.8777"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100"
                    />
                  </label>
                </>
              )}

              <div className="mt-2 flex items-center justify-end gap-2 sm:col-span-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-700 px-4 py-2 text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-60"
                >
                  {saving ? "Saving..." : editingTeam ? "Save Changes" : "Create Team"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AuthenticatedShell>
  );
}
