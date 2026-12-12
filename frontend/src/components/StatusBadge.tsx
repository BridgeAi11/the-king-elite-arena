interface StatusBadgeProps {
  label: string;
  tone?: "success" | "danger" | "crimson" | "indigo" | "amber" | "slate" | "obsidian";
}

const TONE_CLASSES: Record<NonNullable<StatusBadgeProps["tone"]>, string> = {
  success: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  danger: "bg-red-50 text-[#E52424] ring-red-600/20",
  crimson: "bg-red-50 text-[#E52424] ring-red-600/25",
  indigo: "bg-[#171717] text-white ring-zinc-900/20",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20",
  slate: "bg-[#F3F4F6] text-[#252525] ring-zinc-500/20",
  obsidian: "bg-[#171717] text-white ring-zinc-800/30",
};

export function StatusBadge({ label, tone = "slate" }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}
