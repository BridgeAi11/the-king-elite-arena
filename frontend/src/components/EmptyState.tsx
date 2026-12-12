import type { LucideIcon } from "lucide-react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#E5E7EB] bg-white px-6 py-10 text-center">
      <div className="rounded-full bg-[#F7F8FA] p-3 text-[#4B5563]">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-sm font-semibold text-[#171717]">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-[#4B5563]">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}
