import { useState, type FormEvent } from "react";
import { ArrowLeft, AlertCircle, Lock, Mail, ShieldCheck } from "lucide-react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../hooks/useAuth";
import { extractApiError } from "../utils/format";

export function LoginPage() {
  const { user, isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (isAuthenticated && user) {
    const dest = user.role?.name === "ADMIN" ? "/admin/dashboard" : "/staff/dashboard";
    return <Navigate to={dest} replace />;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      const authenticatedUser = await login({ email: email.trim(), password });
      const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname;
      const defaultPath =
        authenticatedUser.role?.name === "ADMIN" ? "/admin/dashboard" : "/staff/dashboard";
      navigate(from && from !== "/login" ? from : defaultPath, { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Unable to sign in. Please verify your credentials."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col justify-center bg-obsidian-950 px-4 py-10 sm:px-6">
      <div
        className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_top,rgba(220,38,38,0.18),transparent_48%)]"
        aria-hidden="true"
      />

      <div className="relative mx-auto w-full max-w-md">
        <div className="mb-5 flex items-center justify-between">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-300 transition hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Public Website
          </Link>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-red-400">
            Internal Console
          </span>
        </div>

        <div className="rounded-3xl border border-zinc-800 bg-white p-6 shadow-elevated sm:p-8">
          <div className="mb-6 flex flex-col items-center text-center">
            <BrandLogo
              variant="full"
              theme="light"
              size="lg"
              subtitle="Admin & Staff Operations Portal"
            />
          </div>

          <div className="mb-6 rounded-2xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs text-zinc-600">
            <div className="flex items-center gap-2 font-semibold text-zinc-900">
              <ShieldCheck className="h-4 w-4 text-red-600" />
              Authorized Personnel Only
            </div>
            <p className="mt-1 leading-relaxed">
              Shared Badminton &amp; Pickleball facility management. Sign in with your Admin or
              Front Desk Staff account.
            </p>
          </div>

          {error ? (
            <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-xs font-semibold text-zinc-700">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="staff@kingelitearena.com"
                  className="w-full rounded-xl border border-zinc-300 py-2.5 pl-9 pr-3 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-red-600 focus:outline-none focus:ring-2 focus:ring-red-600/15"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-xs font-semibold text-zinc-700">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
                <input
                  id="password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-zinc-300 py-2.5 pl-9 pr-3 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-red-600 focus:outline-none focus:ring-2 focus:ring-red-600/15"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white shadow-crimsonGlow transition hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSubmitting ? "Signing In..." : "Sign In"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
