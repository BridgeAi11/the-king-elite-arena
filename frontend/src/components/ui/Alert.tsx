import { AlertCircle, CheckCircle2, Info, AlertTriangle } from "lucide-react";
import type { ReactNode } from "react";

interface AlertProps {
  tone?: "info" | "success" | "warning" | "error";
  title?: string;
  children: ReactNode;
  className?: string;
}

const ALERT_STYLES = {
  info: {
    box: "border-zinc-300 bg-zinc-50 text-zinc-800",
    icon: Info,
    iconColor: "text-zinc-600",
  },
  success: {
    box: "border-emerald-200 bg-emerald-50 text-emerald-900",
    icon: CheckCircle2,
    iconColor: "text-emerald-600",
  },
  warning: {
    box: "border-amber-200 bg-amber-50 text-amber-900",
    icon: AlertTriangle,
    iconColor: "text-amber-600",
  },
  error: {
    box: "border-red-200 bg-red-50 text-red-900",
    icon: AlertCircle,
    iconColor: "text-red-600",
  },
};

export function Alert({ tone = "info", title, children, className = "" }: AlertProps) {
  const cfg = ALERT_STYLES[tone];
  const Icon = cfg.icon;
  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${cfg.box} ${className}`}>
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${cfg.iconColor}`} />
      <div className="min-w-0">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div className={title ? "mt-0.5 text-xs opacity-90" : ""}>{children}</div>
      </div>
    </div>
  );
}
