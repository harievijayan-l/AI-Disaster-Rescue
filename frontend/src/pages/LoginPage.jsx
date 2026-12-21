import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff, Lock, Mail, ShieldAlert, ShieldCheck } from "lucide-react";
import { Tactical3DBackground } from "../components/background/Tactical3DBackground";
import { useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { login, getDashboardPathForRole, sessionNotice, clearSessionNotice } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearSessionNotice();
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (!password) {
      setError("Please enter your password.");
      return;
    }

    setError("");
    setSubmitting(true);
    try {
      const session = await login({ email: trimmedEmail, password });
      const destination = session?.redirect_to || getDashboardPathForRole(session?.user?.role);
      navigate(destination, { replace: true });
    } catch (err) {
      setError(err?.message || "Sign in failed. Please check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden px-4 py-10 text-slate-100 sm:px-6 lg:px-8">
      <Tactical3DBackground active alertCount={0} />

      <div className="relative z-10 mx-auto grid w-full max-w-4xl items-center gap-8 animate-page-slide-next lg:grid-cols-12">
        <section className="hidden space-y-5 lg:col-span-6 lg:block">
          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-1.5 text-xs font-medium text-emerald-300">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Argon2id + HttpOnly JWT + CSRF Auth
          </div>

          <div className="flex items-center gap-4">
            <div className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl border border-sky-500/40 bg-sky-500/15 text-sky-400">
              <div className="absolute inset-1 rounded-xl border border-dashed border-sky-400/40 animate-radar-spin" />
              <ShieldAlert className="relative h-7 w-7" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white">
                AI-Based Disaster Intelligence &amp; Rescue Coordination
              </h1>
              <p className="mt-1 text-xs text-slate-400">
                Role-verified access for Admins, Officers, Rescue Teams, and Citizens.
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800/90 glass-panel p-4 text-xs leading-relaxed text-slate-300">
            Authentication tokens are stored strictly in server-issued{" "}
            <code className="text-sky-300">HttpOnly</code> cookies and verified against PostgreSQL
            RBAC rules on every API call.
          </div>
        </section>

        <section className="mx-auto w-full max-w-md lg:col-span-6">
          <form
            onSubmit={handleSubmit}
            noValidate
            className="space-y-5 rounded-2xl border border-slate-800/90 glass-panel p-6 shadow-2xl sm:p-8"
          >
            <div>
              <h2 className="text-xl font-bold tracking-tight text-white">Sign In</h2>
              <p className="mt-1 text-xs text-slate-400">
                You will be redirected to your verified role dashboard automatically.
              </p>
            </div>

            {sessionNotice && !error && (
              <div
                role="status"
                className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200 animate-slide-up"
              >
                {sessionNotice}
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200 animate-slide-up"
              >
                {error}
              </div>
            )}

            <div>
              <label htmlFor="login-email" className="block text-xs font-medium text-slate-300">
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@agency.org"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950/90 py-2.5 pr-3 pl-9 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="block text-xs font-medium text-slate-300">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950/90 py-2.5 pr-10 pl-9 text-sm text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-200"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-gradient-to-r from-sky-500 to-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign In"}
            </button>

            <p className="text-center text-xs text-slate-400">
              Need an account?{" "}
              <Link to="/register" className="font-medium text-sky-400 hover:text-sky-300">
                Register here
              </Link>
            </p>
          </form>
        </section>
      </div>
    </div>
  );
}
