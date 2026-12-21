import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext";
import { Tactical3DBackground } from "../components/background/Tactical3DBackground";

export function ProtectedRoute({ allowedRoles, children }) {
  const { user, authLoading } = useAuth();
  const location = useLocation();

  if (authLoading) {
    return (
      <div className="relative flex min-h-screen items-center justify-center text-slate-100">
        <Tactical3DBackground active alertCount={0} />
        <div
          role="status"
          aria-live="polite"
          className="relative z-10 flex flex-col items-center gap-3 rounded-2xl border border-slate-800 glass-panel px-8 py-6 text-center shadow-2xl"
        >
          <div className="h-9 w-9 animate-spin rounded-full border-2 border-sky-400 border-t-transparent" />
          <p className="text-sm font-medium text-white">Verifying secure session...</p>
          <p className="text-xs text-slate-400">Checking HttpOnly JWT credentials with FastAPI</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (Array.isArray(allowedRoles) && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
    return (
      <Navigate
        to="/unauthorized"
        replace
        state={{ attemptedPath: location.pathname, requiredRoles: allowedRoles }}
      />
    );
  }

  return children;
}

export function PublicOnlyRoute({ children }) {
  const { user, authLoading, getDashboardPathForRole } = useAuth();

  if (authLoading) {
    return (
      <div className="relative flex min-h-screen items-center justify-center text-slate-100">
        <Tactical3DBackground active alertCount={0} />
        <div
          role="status"
          className="relative z-10 flex items-center gap-3 rounded-xl border border-slate-800 glass-panel px-6 py-4 text-sm text-slate-200"
        >
          <ShieldAlert className="h-5 w-5 text-sky-400 animate-pulse" aria-hidden="true" />
          Checking authentication status...
        </div>
      </div>
    );
  }

  if (user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  return children;
}
