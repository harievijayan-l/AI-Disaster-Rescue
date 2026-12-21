import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Bell,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Pause,
  Play,
  PlusCircle,
  Radio,
  ShieldAlert,
  Users,
  X,
} from "lucide-react";
import { Tactical3DBackground } from "../background/Tactical3DBackground";

export const NAV_ITEMS = [
  { id: "dashboard", label: "Admin Dashboard", shortLabel: "Dashboard", icon: LayoutDashboard },
  { id: "disasters", label: "Disaster Monitoring", shortLabel: "Disasters", icon: Activity },
  { id: "sos", label: "Emergency SOS", shortLabel: "SOS Triage", icon: AlertTriangle },
  { id: "teams", label: "Rescue Teams", shortLabel: "Rescue Teams", icon: Users },
  { id: "map", label: "Interactive Map", shortLabel: "Tactical Map", icon: Map },
  { id: "analytics", label: "Analytics", shortLabel: "Analytics", icon: BarChart3 },
];

export function DashboardLayout({
  activePage,
  transitionDirection = "next",
  onNavigate,
  session,
  onLogout,
  pendingSosCount,
  criticalIncidentCount,
  isLiveSimActive,
  onToggleLiveSim,
  onSimulateIncomingSos,
  pendingSosItems = [],
  onAcknowledgeSos,
  children,
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [utcTime, setUtcTime] = useState(() =>
    new Date().toISOString().slice(11, 19)
  );

  useEffect(() => {
    const timer = setInterval(() => {
      setUtcTime(new Date().toISOString().slice(11, 19));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const currentIdx = Math.max(
    0,
    NAV_ITEMS.findIndex((item) => item.id === activePage)
  );
  const currentNav = NAV_ITEMS[currentIdx] || NAV_ITEMS[0];
  const prevNav = NAV_ITEMS[(currentIdx - 1 + NAV_ITEMS.length) % NAV_ITEMS.length];
  const nextNav = NAV_ITEMS[(currentIdx + 1) % NAV_ITEMS.length];

  const handleSelectNav = (pageId, directionOverride = null) => {
    onNavigate(pageId, directionOverride);
    setMobileMenuOpen(false);
    setAlertsOpen(false);
  };

  const renderSidebarContent = (isMobile = false) => {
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
                <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-sky-500/40 bg-sky-500/15 text-sky-400 shadow-[0_0_20px_rgba(14,165,233,0.18)]">
                  <ShieldAlert className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-xs font-bold uppercase tracking-wider text-white">
                    RESCUE-AI
                  </p>
                  <p className="truncate text-[11px] text-slate-400">Command Center</p>
                </div>
              </div>
            )}

            {isMobile ? (
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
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
                title={compact ? "Expand slide bar" : "Collapse slide bar"}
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

          <nav className="space-y-1.5 px-2.5 py-4" aria-label="Command Center Navigation">
            {NAV_ITEMS.map((item, idx) => {
              const Icon = item.icon;
              const isActive = item.id === activePage;
              const badgeCount =
                item.id === "sos"
                  ? pendingSosCount
                  : item.id === "disasters"
                    ? criticalIncidentCount
                    : 0;

              return (
                <button
                  key={item.id}
                  type="button"
                  title={compact ? item.label : undefined}
                  onClick={() => handleSelectNav(item.id)}
                  className={`group relative flex w-full items-center rounded-xl py-2.5 text-left text-sm font-medium transition-all duration-200 ${
                    compact ? "justify-center px-2" : "justify-between px-3"
                  } ${
                    isActive
                      ? "bg-gradient-to-r from-sky-500/25 via-sky-500/12 to-transparent text-sky-300 ring-1 ring-sky-500/40 shadow-[0_0_18px_rgba(56,189,248,0.16)]"
                      : "text-slate-300 hover:translate-x-0.5 hover:bg-slate-800/80 hover:text-white"
                  }`}
                >
                  {isActive && (
                    <span className="absolute top-1.5 bottom-1.5 left-0 w-1 rounded-r-full bg-sky-400 shadow-[0_0_10px_#38bdf8]" />
                  )}

                  <span className="flex items-center gap-3 min-w-0">
                    <Icon
                      className={`h-4 w-4 shrink-0 transition ${
                        isActive ? "text-sky-400" : "text-slate-400 group-hover:text-slate-200"
                      }`}
                      aria-hidden="true"
                    />
                    {!compact && (
                      <span className="truncate">{item.label}</span>
                    )}
                  </span>

                  {!compact && badgeCount > 0 && (
                    <span className="rounded-full bg-rose-500/20 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300 ring-1 ring-rose-500/30">
                      {badgeCount}
                    </span>
                  )}
                  {!compact && badgeCount === 0 && (
                    <span className="font-mono text-[10px] text-slate-600">0{idx + 1}</span>
                  )}
                  {compact && badgeCount > 0 && (
                    <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-rose-400" />
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="space-y-3 border-t border-slate-800/90 p-3">
          {!compact && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-3">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Active Operator
                </span>
                <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
              </div>
              <p className="mt-1 truncate text-xs font-medium text-white">{session.email}</p>
              <p className="mt-0.5 text-[11px] text-sky-400">{session.role}</p>
            </div>
          )}
          <button
            type="button"
            onClick={onLogout}
            title={compact ? "Sign Out" : undefined}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-2 text-xs font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800"
          >
            <LogOut className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {!compact && <span>Sign Out</span>}
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="relative flex min-h-screen text-slate-100">
      {/* Live 3D Animated Tactical Canvas Background */}
      <Tactical3DBackground
        active={isLiveSimActive}
        alertCount={pendingSosCount + criticalIncidentCount}
      />

      {/* Desktop Animated Collapsible Slide Bar */}
      <aside
        className={`relative z-20 hidden shrink-0 border-r border-slate-800/90 transition-all duration-300 ease-in-out lg:block ${
          sidebarCollapsed ? "w-20" : "w-64"
        }`}
      >
        <div className="sticky top-0 h-screen">{renderSidebarContent(false)}</div>
      </aside>

      {/* Mobile Slide-Over Drawer */}
      <div
        aria-hidden={!mobileMenuOpen}
        className={`fixed inset-0 z-50 flex transition-opacity duration-300 lg:hidden ${
          mobileMenuOpen ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0"
        }`}
      >
        <div
          className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm"
          onClick={() => setMobileMenuOpen(false)}
        />
        <aside
          className={`relative z-10 w-72 border-r border-slate-800 transition-transform duration-300 ease-out ${
            mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {renderSidebarContent(true)}
        </aside>
      </div>

      {/* Main Content */}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/75 backdrop-blur-xl">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation"
                className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 hover:bg-slate-800 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-lg font-semibold tracking-tight text-white">
                  {currentNav.label}
                </h1>
                <p className="text-xs text-slate-400">
                  AI-Based Disaster Intelligence &amp; Rescue Coordination System
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="hidden rounded-lg border border-slate-800 bg-slate-900/80 px-2.5 py-1.5 font-mono text-xs text-slate-300 sm:inline-block">
                {utcTime} UTC
              </span>

              {onToggleLiveSim && (
                <button
                  type="button"
                  onClick={onToggleLiveSim}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                    isLiveSimActive
                      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20"
                      : "border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800"
                  }`}
                >
                  {isLiveSimActive ? (
                    <>
                      <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                      Sim Live
                    </>
                  ) : (
                    <>
                      <Play className="h-3.5 w-3.5" aria-hidden="true" />
                      Sim Paused
                    </>
                  )}
                </button>
              )}

              {onSimulateIncomingSos && (
                <button
                  type="button"
                  onClick={onSimulateIncomingSos}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-2.5 py-1.5 text-xs font-medium text-sky-300 transition hover:bg-sky-500/25"
                >
                  <PlusCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  Simulate SOS
                </button>
              )}

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setAlertsOpen((v) => !v)}
                  aria-label="Toggle pending alerts"
                  className="relative rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 transition hover:border-slate-700 hover:text-white"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  {pendingSosCount > 0 && (
                    <span className="absolute -top-1 -right-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-500 px-1 font-mono text-[10px] font-bold text-white">
                      {pendingSosCount}
                    </span>
                  )}
                </button>

                {alertsOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-800 bg-slate-900 p-4 shadow-2xl animate-slide-up">
                    <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                      <p className="text-xs font-semibold text-white">
                        Pending SOS Queue ({pendingSosCount})
                      </p>
                      <button
                        type="button"
                        onClick={() => handleSelectNav("sos")}
                        className="text-[11px] font-medium text-sky-400 hover:text-sky-300"
                      >
                        Open SOS Console
                      </button>
                    </div>
                    <div className="mt-3 max-h-64 space-y-2.5 overflow-y-auto">
                      {pendingSosItems.length === 0 ? (
                        <p className="text-xs text-slate-400">
                          All incoming SOS alerts acknowledged.
                        </p>
                      ) : (
                        pendingSosItems.map((sos) => (
                          <div
                            key={sos.id}
                            className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-amber-400">{sos.id}</span>
                              <span className="text-[10px] text-rose-300">{sos.urgency}</span>
                            </div>
                            <p className="mt-0.5 font-medium text-white">{sos.callerAlias}</p>
                            <p className="truncate text-[11px] text-slate-400">{sos.location}</p>
                            {onAcknowledgeSos && (
                              <button
                                type="button"
                                onClick={() => onAcknowledgeSos(sos.id)}
                                className="mt-2 rounded bg-sky-500 px-2 py-1 text-[11px] font-semibold text-slate-950 hover:bg-sky-400"
                              >
                                Acknowledge
                              </button>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>

              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-300">
                <Radio className="h-3 w-3" aria-hidden="true" />
                Mock Data Mode · Backend Disconnected
              </span>
            </div>
          </div>

          {/* Integrated Live Workflow Stepper Bar */}
          <div className="flex items-center justify-between gap-3 border-t border-slate-800/70 bg-slate-950/50 px-4 py-2 sm:px-6">
            <div className="flex items-center gap-1.5 overflow-x-auto py-0.5">
              {NAV_ITEMS.map((step, idx) => {
                const isCurrent = step.id === activePage;
                return (
                  <button
                    key={step.id}
                    type="button"
                    onClick={() => handleSelectNav(step.id)}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                      isCurrent
                        ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40"
                        : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
                    }`}
                  >
                    <span className="font-mono text-[10px] opacity-80">{idx + 1}.</span>
                    {step.shortLabel}
                  </button>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => handleSelectNav(nextNav.id, "next")}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-gradient-to-r from-sky-500 to-cyan-400 px-3 py-1 text-xs font-semibold text-slate-950 shadow-sm shadow-sky-500/25 transition hover:brightness-110"
            >
              <span>Next: {nextNav.shortLabel}</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
          {/* Animated Live Page Transition Container */}
          <div
            key={activePage}
            className={
              transitionDirection === "prev"
                ? "animate-page-slide-prev"
                : "animate-page-slide-next"
            }
          >
            {children}
          </div>

          {/* Bottom Live Integration Flow Footer */}
          <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/90 glass-panel px-4 py-3 text-xs">
            <button
              type="button"
              onClick={() => handleSelectNav(prevNav.id, "prev")}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/90 px-3.5 py-2 font-medium text-slate-200 transition hover:border-slate-600 hover:text-white"
            >
              <ArrowLeft className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Previous: {prevNav.label}
            </button>

            <span className="font-mono text-[11px] text-slate-400">
              Module {currentIdx + 1} of {NAV_ITEMS.length} · Live UI Flow Preview
            </span>

            <button
              type="button"
              onClick={() => handleSelectNav(nextNav.id, "next")}
              className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-sky-500 to-cyan-400 px-4 py-2 font-semibold text-slate-950 shadow-md shadow-sky-500/20 transition hover:brightness-110"
            >
              Move Next: {nextNav.label}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </footer>
        </main>
      </div>
    </div>
  );
}
