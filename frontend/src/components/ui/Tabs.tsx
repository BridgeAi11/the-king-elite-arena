import type { LucideIcon } from "lucide-react";

export interface TabItem<T extends string> {
  id: T;
  label: string;
  icon?: LucideIcon;
  count?: number;
}

interface TabsProps<T extends string> {
  items: TabItem<T>[];
  active: T;
  onChange: (id: T) => void;
  className?: string;
}

export function Tabs<T extends string>({
  items,
  active,
  onChange,
  className = "",
}: TabsProps<T>) {
  return (
    <div
      className={`flex items-center gap-1.5 overflow-x-auto border-b border-[#E5E7EB] pb-2.5 no-scrollbar ${className}`}
      role="tablist"
    >
      {items.map((item) => {
        const Icon = item.icon;
        const isActive = item.id === active;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(item.id)}
            className={`inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-2 text-xs font-semibold transition sm:text-sm ${
              isActive
                ? "bg-[#E52424] text-white"
                : "text-[#525252] hover:bg-[#F3F4F6] hover:text-[#171717]"
            }`}
          >
            {Icon ? (
              <Icon className={`h-4 w-4 ${isActive ? "text-white" : "text-[#525252]"}`} />
            ) : null}
            <span>{item.label}</span>
            {item.count !== undefined ? (
              <span
                className={`rounded-md px-1.5 py-0.5 text-[11px] font-bold ${
                  isActive ? "bg-white/20 text-white" : "bg-[#F3F4F6] text-[#171717]"
                }`}
              >
                {item.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
