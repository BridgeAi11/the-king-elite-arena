import { AlertTriangle } from "lucide-react";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: "danger" | "primary";
  isPending?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "primary",
  isPending = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-xl">
        <div className="flex items-start gap-3">
          <div
            className={`shrink-0 rounded-full p-2 ${
              variant === "danger"
                ? "bg-red-50 text-[#E52424]"
                : "bg-[#F3F4F6] text-[#171717]"
            }`}
          >
            <AlertTriangle className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h3 className="text-base font-semibold text-[#171717]">{title}</h3>
            <p className="mt-1 text-sm text-[#525252]">{description}</p>
          </div>
        </div>
        <div className="mt-6 flex flex-wrap justify-end gap-2.5">
          <button
            type="button"
            disabled={isPending}
            onClick={onCancel}
            className="inline-flex h-9 items-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-xs font-semibold text-[#252525] hover:bg-[#F3F4F6] disabled:opacity-50"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={isPending}
            onClick={onConfirm}
            className={`inline-flex h-9 items-center rounded-lg px-4 text-xs font-semibold text-white disabled:opacity-50 ${
              variant === "danger"
                ? "bg-[#E52424] hover:bg-red-700"
                : "bg-[#171717] hover:bg-zinc-800"
            }`}
          >
            {isPending ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
