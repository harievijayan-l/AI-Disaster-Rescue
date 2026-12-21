import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  ClipboardList,
  CloudOff,
  History,
  Lock,
  LogOut,
  Map,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Shield,
  ShieldAlert,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { NotificationCenter } from "../notifications/NotificationCenter";
import { StatusBadge } from "../StatusBadge";
import { Tactical3DBackground } from "../background/Tactical3DBackground";

const ROLE_NAV_CONFIG = {
  ADMIN: [
    { to: "/admin", label: "Admin Console", icon: Shield },
    { to: "/map", label: "GIS Disaster Map", icon: Map },
    { to: "/teams", label: "Rescue Teams", icon: Users },
    { to: "/assignments", label: "Assignments", icon: ClipboardList },
    { to: "/assignments/history", label: "Mission History", icon: History },
    { to: "/analytics", label: "Analytics", icon: BarChart3 },
    { to: "/offline-sim", label: "Offline Queue", icon: CloudOff },
  ],
  OFFICER: [
    { to: "/officer", label: "Officer Command", icon: Activity },
    { to: "/map", label: "GIS Disaster Map", icon: Map },
    { to: "/teams", label: "Rescue Teams", icon: Users },
    { to: "/assignments", label: "Assignments", icon: ClipboardList },
    { to: "/assignments/history", label: "Mission History", icon: History },
    { to: "/analytics", label: "Analytics", icon: BarChart3 },
    { to: "/offline-sim", label: "Offline Queue", icon: CloudOff },
  ],
  RESCUE_MEMBER: [
    { to: "/rescue", label: "Rescue Missions", icon: Users },
    { to: "/map", label: "GIS Disaster Map", icon: Map },
    { to: "/teams", label: "My Team", icon: Users },
    { to: "/assignments", label: "Assignments", icon: ClipboardList },
    { to: "/assignments/history", label: "Mission History", icon: History },
    { to: "/offline-sim", label: "Offline Queue", icon: CloudOff },
  ],
  CITIZEN: [
    { to: "/citizen", label: "Citizen Portal", icon: UserCheck },
    { to: "/map", label: "GIS Disaster Map", icon: Map },
    { to: "/offline-sim", label: "Offline Queue", icon: CloudOff },
  ],
};

export function AuthenticatedShell({ title, subtitle, children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);

  const navLinks = ROLE_NAV_CONFIG[user?.role] || [];

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
      navigate("/login", { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const renderSidebar = (isMobile = false) => {
    const compact = !isMobile && sidebarCollapsed;

    return (
      <div className="flex h-full flex-col justify-between bg-slate-900/90 backdrop-blur-xl text-slate-100">
        <div>
          <div
            className={`flex items-center border-b border-slate-800/90 py-4 ${
              compact ? "justify-center px-2" : "justify-between px-4"
            }`}
          >
            {!compact && (
              <div className="flex items-center gap-3 overflow-hidden">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-sky-500/40 bg-sky-500/15 text-sky-400">
                  <ShieldAlert className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-xs font-bold uppercase tracking-wider text-white">
                    RESCUE-AI
                  </p>
                  <p className="truncate text-[11px] text-slate-400">Verified RBAC</p>
                </div>
              </div>
            )}

            {isMobile ? (
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setSidebarCollapsed((v) => !v)}
                aria-label={compact ? "Expand slide bar" : "Collapse slide bar"}
                className="rounded-lg border border-slate-800 bg-slate-950/70 p-1.5 text-slate-300 transition hover:border-sky-500/40 hover:text-sky-300"
              >
                {compact ? (
                  <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            )}
          </div>

          <nav className="space-y-1.5 px-2.5 py-4" aria-label="Role Navigation">
            {navLinks.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  title={compact ? item.label : undefined}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                      compact ? "justify-center px-2" : ""
                    } ${
                      isActive
                        ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40"
                        : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {!compact && <span>{item.label}</span>}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="space-y-3 border-t border-slate-800/90 p-3">
          {!compact && user && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-3">
              <p className="truncate text-xs font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-[11px] text-slate-400">{user.email}</p>
              <div className="mt-2">
                <StatusBadge tone="info" label={user.role} />
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            disabled={signingOut}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-60"
          >
            <LogOut className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {!compact && <span>{signingOut ? "Signing Out..." : "Sign Out"}</span>}
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="relative flex min-h-screen text-slate-100">
      <Tactical3DBackground active alertCount={0} />

      <aside
        className={`relative z-20 hidden shrink-0 border-r border-slate-800/90 transition-all duration-300 lg:block ${
          sidebarCollapsed ? "w-20" : "w-64"
        }`}
      >
        <div className="sticky top-0 h-screen">{renderSidebar(false)}</div>
      </aside>

      <div
        aria-hidden={!mobileOpen}
        className={`fixed inset-0 z-50 flex transition-opacity duration-300 lg:hidden ${
          mobileOpen ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0"
        }`}
      >
        <div
          className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm"
          onClick={() => setMobileOpen(false)}
        />
        <aside
          className={`relative z-10 w-72 border-r border-slate-800 transition-transform duration-300 ${
            mobileOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {renderSidebar(true)}
        </aside>
      </div>

      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/80 backdrop-blur-xl">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
                className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 hover:bg-slate-800 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-lg font-semibold tracking-tight text-white">{title}</h1>
                <p className="text-xs text-slate-400">{subtitle}</p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <NotificationCenter />
              <span className="hidden items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300 sm:inline-flex">
                <Lock className="h-3 w-3" aria-hidden="true" />
                HttpOnly JWT + CSRF Protected
              </span>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 animate-page-slide-next">
          {children}
        </main>
      </div>
    </div>
  );
}
