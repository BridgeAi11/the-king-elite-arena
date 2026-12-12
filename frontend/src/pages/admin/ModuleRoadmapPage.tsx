import { Link } from "react-router-dom";
import { Layers } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";

interface ModuleRoadmapPageProps {
  title: string;
  phase: string;
  description: string;
}

export function ModuleRoadmapPage({ title, phase, description }: ModuleRoadmapPageProps) {
  return (
    <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-red-50 p-2.5 text-[#E52424]">
            <Layers className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-[#171717]">{title}</h2>
            <p className="text-sm text-zinc-500">{description}</p>
          </div>
        </div>
        <StatusBadge label={`Scheduled in ${phase}`} tone="indigo" />
      </div>

      <div className="mt-6 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 text-sm text-[#525252]">
        Database tables and foreign keys for this module are already provisioned in the initial
        PostgreSQL migration. API endpoints and UI workflows for <span className="font-semibold">{title}</span> will
        be enabled in <span className="font-semibold">{phase}</span>.
      </div>

      <div className="mt-5">
        <Link
          to="/admin/dashboard"
          className="inline-flex items-center rounded-xl border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
        >
          Back to Admin Dashboard
        </Link>
      </div>
    </div>
  );
}
