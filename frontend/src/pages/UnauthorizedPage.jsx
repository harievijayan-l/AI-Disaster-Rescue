import { Link, useLocation } from "react-router-dom";
import { ShieldOff } from "lucide-react";
import { Tactical3DBackground } from "../components/background/Tactical3DBackground";
import { useAuth } from "../auth/AuthContext";

export function UnauthorizedPage() {
  const { user, getDashboardPathForRole } = useAuth();
  const location = useLocation();
  const attemptedPath = location.state?.attemptedPath;

  const returnPath = user ? getDashboardPathForRole(user.role) : "/login";

  return (
    <div className="relative flex min-h-screen items-center justify-center px-4 text-slate-100">
      <Tactical3DBackground active alertCount={1} />
      <div className="relative z-10 max-w-md rounded-2xl border border-rose-500/40 glass-panel p-8 text-center shadow-2xl">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-rose-500/40 bg-rose-500/15 text-rose-400">
          <ShieldOff className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="mt-4 text-xl font-bold text-white">403 · Unauthorized Access</h1>
        <p className="mt-2 text-xs leading-relaxed text-slate-300">
          {attemptedPath
            ? `Your verified role (${user?.role || "GUEST"}) does not have permission to access ${attemptedPath}.`
            : "You do not have permission to access the requested page."}
        </p>
        <Link
          to={returnPath}
          className="mt-6 inline-flex items-center justify-center rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
        >
          Return to Authorized Dashboard
        </Link>
      </div>
    </div>
  );
}
