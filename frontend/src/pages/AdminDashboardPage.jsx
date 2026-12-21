import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Shield, UserCheck, Users } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { AuthenticatedShell } from "../components/layout/AuthenticatedShell";
import { DataTable } from "../components/ui/DataTable";
import { StatCard } from "../components/ui/StatCard";
import { useAuth } from "../auth/AuthContext";
import {
  fetchAdminDashboard,
  fetchAllUsers,
  updateUserRole,
  updateUserStatus,
} from "../services/authService";

const ALL_ROLES = ["ADMIN", "OFFICER", "RESCUE_MEMBER", "CITIZEN"];

export function AdminDashboardPage() {
  const { user: currentUser } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyUserId, setBusyUserId] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [summary, userList] = await Promise.all([
        fetchAdminDashboard(),
        fetchAllUsers(),
      ]);
      setDashboard(summary);
      setUsers(userList);
    } catch (err) {
      setError(err?.message || "Failed to load Admin dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRoleChange = async (userId, nextRole) => {
    setBusyUserId(userId);
    setError("");
    try {
      const updated = await updateUserRole(userId, nextRole);
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      const refreshed = await fetchAdminDashboard();
      setDashboard(refreshed);
    } catch (err) {
      setError(err?.message || "Unable to update user role.");
    } finally {
      setBusyUserId(null);
    }
  };

  const handleStatusToggle = async (targetUser) => {
    setBusyUserId(targetUser.id);
    setError("");
    try {
      const updated = await updateUserStatus(targetUser.id, !targetUser.is_active);
      setUsers((prev) => prev.map((u) => (u.id === targetUser.id ? updated : u)));
      const refreshed = await fetchAdminDashboard();
      setDashboard(refreshed);
    } catch (err) {
      setError(err?.message || "Unable to update user status.");
    } finally {
      setBusyUserId(null);
    }
  };

  const columns = [
    {
      key: "full_name",
      header: "User",
      render: (row) => (
        <div>
          <p className="font-medium text-white">{row.full_name}</p>
          <p className="text-xs text-slate-400">{row.email}</p>
        </div>
      ),
    },
    {
      key: "role",
      header: "Assigned Role",
      render: (row) => (
        <select
          aria-label={`Assign role for ${row.email}`}
          value={row.role}
          disabled={busyUserId === row.id || row.id === currentUser?.id}
          onChange={(e) => handleRoleChange(row.id, e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white disabled:opacity-60"
        >
          {ALL_ROLES.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
      ),
    },
    {
      key: "is_active",
      header: "Account Status",
      render: (row) => (
        <StatusBadge
          tone={row.is_active ? "success" : "error"}
          label={row.is_active ? "Active" : "Suspended"}
        />
      ),
    },
    {
      key: "actions",
      header: "Access Control",
      render: (row) => (
        <button
          type="button"
          disabled={busyUserId === row.id || row.id === currentUser?.id}
          onClick={() => handleStatusToggle(row)}
          className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {row.id === currentUser?.id
            ? "Current Admin"
            : row.is_active
              ? "Suspend"
              : "Activate"}
        </button>
      ),
    },
  ];

  return (
    <AuthenticatedShell
      title="Admin Dashboard"
      subtitle="Manage system users, assign staff roles, and oversee all disaster system modules"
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
            Loading verified Admin dashboard from FastAPI...
          </div>
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                title="Total Registered Users"
                value={dashboard?.total_users ?? 0}
                subtitle="Live count from PostgreSQL users table"
                icon={Users}
                accent="sky"
              />
              <StatCard
                title="Active Accounts"
                value={dashboard?.active_users ?? 0}
                subtitle="Enabled accounts able to authenticate"
                icon={UserCheck}
                accent="emerald"
              />
              <StatCard
                title="Officers & Admins"
                value={
                  (dashboard?.role_counts?.ADMIN ?? 0) +
                  (dashboard?.role_counts?.OFFICER ?? 0)
                }
                subtitle={`${dashboard?.role_counts?.ADMIN ?? 0} Admins · ${dashboard?.role_counts?.OFFICER ?? 0} Officers`}
                icon={Shield}
                accent="amber"
              />
              <StatCard
                title="Field Rescue & Citizens"
                value={
                  (dashboard?.role_counts?.RESCUE_MEMBER ?? 0) +
                  (dashboard?.role_counts?.CITIZEN ?? 0)
                }
                subtitle={`${dashboard?.role_counts?.RESCUE_MEMBER ?? 0} Rescue · ${dashboard?.role_counts?.CITIZEN ?? 0} Citizens`}
                icon={Users}
                accent="rose"
              />
            </section>

            <section className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    User &amp; Staff Role Management
                  </h2>
                  <p className="text-xs text-slate-400">
                    Role updates immediately increment token_version in PostgreSQL to revoke stale
                    JWTs.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={loadData}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Refresh Users
                </button>
              </div>
              <DataTable
                columns={columns}
                rows={users}
                emptyMessage="No user accounts found in database."
              />
            </section>

            <section className="rounded-xl border border-slate-800 glass-panel p-5">
              <h3 className="text-sm font-semibold text-white">Verified Backend Permissions</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {(dashboard?.permissions || []).map((perm) => (
                  <span
                    key={perm}
                    className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2.5 py-1 font-mono text-xs text-sky-300"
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
