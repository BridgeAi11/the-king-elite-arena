import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

export function UnauthorizedPage() {
  const { user } = useAuth();
  const homePath = user?.role.name === "ADMIN" ? "/admin/dashboard" : "/staff/dashboard";

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
      <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-100 text-rose-600">
          <ShieldAlert className="h-6 w-6" />
        </div>
        <h1 className="mt-4 text-lg font-bold text-zinc-900">Access Restricted</h1>
        <p className="mt-2 text-sm text-zinc-600">
          Your account role ({user?.role.name ?? "Unknown"}) does not have permission to view this
          section.
        </p>
        <Link
          to={homePath}
          className="mt-6 inline-flex items-center justify-center rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
        >
          Return to Dashboard
        </Link>
      </div>
    </div>
  );
}
