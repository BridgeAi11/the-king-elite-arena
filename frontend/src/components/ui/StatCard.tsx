import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

interface StatCardProps {
  label: string;
  value: string | number;
  hint?: string;
  icon: LucideIcon;
  tone?: "default" | "crimson" | "emerald" | "amber" | "obsidian";
  badge?: ReactNode;
  to?: string;
}

const ICON_BG: Record<NonNullable<StatCardProps["tone"]>, string> = {
  default: "bg-[#F7F8FA] text-[#4B5563]",
  crimson: "bg-red-50 text-[#E52424]",
  emerald: "bg-emerald-50 text-emerald-700",
  amber: "bg-amber-50 text-amber-700",
  obsidian: "bg-[#171717] text-white",
};

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "default",
  badge,
  to,
}: StatCardProps) {
  const inner = (
    <div className="flex h-full flex-col justify-between rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm transition-colors hover:border-zinc-300">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#4B5563]">
          {label}
        </span>
        <div className={`shrink-0 rounded-lg p-1.5 ${ICON_BG[tone]}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
      <div className="mt-2.5 flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-xl font-bold tracking-tight text-[#171717]">{value}</span>
        {badge}
      </div>
      {hint ? <p className="mt-1 text-xs text-[#4B5563]">{hint}</p> : null}
    </div>
  );

  if (to) {
    return (
      <Link
        to={to}
        className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E52424]"
      >
        {inner}
      </Link>
    );
  }
  return inner;
}
