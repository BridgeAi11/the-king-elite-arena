import { useEffect, useState } from "react";
import { GitMerge, X } from "lucide-react";
import { customerService } from "../../services/customerService";
import { extractApiError } from "../../utils/format";
import type { Customer } from "../../types/facility";
import { Select } from "../../components/ui/Select";

interface CustomerMergeModalProps {
  open: boolean;
  customers: Customer[];
  initialSource: Customer | null;
  onClose: () => void;
  onMerged: (target: Customer) => void;
}

export function CustomerMergeModal({
  open,
  customers,
  initialSource,
  onClose,
  onMerged,
}: CustomerMergeModalProps) {
  const [sourceId, setSourceId] = useState("");
  const [targetId, setTargetId] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    setSourceId(initialSource?.id ?? "");
    setTargetId("");
    setReason("");
    setError(null);
  }, [open, initialSource]);

  if (!open) return null;

  const activeTargets = customers.filter((c) => c.status === "ACTIVE" && c.id !== sourceId);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!sourceId || !targetId) {
      setError("Select both duplicate source and primary target profiles.");
      return;
    }
    if (reason.trim().length < 3) {
      setError("Provide a short merge reason for the audit log.");
      return;
    }

    setIsSubmitting(true);
    try {
      const merged = await customerService.mergeCustomers({
        source_customer_id: sourceId,
        target_customer_id: targetId,
        reason: reason.trim(),
      });
      onMerged(merged);
    } catch (err) {
      setError(extractApiError(err, "Failed to merge customer profiles."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-lg rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <GitMerge className="h-5 w-5 text-[#E52424]" />
            <h2 className="text-base font-semibold text-[#171717]">Controlled Profile Merge</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-[#525252]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          <p className="text-xs text-[#525252]">
            Reassigns all bookings, memberships, and payments from the duplicate profile into the
            target profile, marks the duplicate inactive, and records an audit log entry.
          </p>

          {error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          ) : null}

          <div>
            <label htmlFor="merge-source" className="block text-sm font-medium text-zinc-700">
              Duplicate Source Profile (Will be deactivated)
            </label>
            <Select
              id="merge-source"
              value={sourceId}
              onChange={(e) => setSourceId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm text-[#171717]"
            >
              <option value="">Select source customer...</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code} · {c.mobile_number})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label htmlFor="merge-target" className="block text-sm font-medium text-zinc-700">
              Surviving Target Profile (ACTIVE)
            </label>
            <Select
              id="merge-target"
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm text-[#171717]"
            >
              <option value="">Select target customer...</option>
              {activeTargets.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code} · {c.mobile_number})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label htmlFor="merge-reason" className="block text-sm font-medium text-zinc-700">
              Merge Reason
            </label>
            <input
              id="merge-reason"
              type="text"
              required
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g., Duplicate entry created with alternate phone format"
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm text-[#171717]"
            />
          </div>

          <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onClose}
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-4 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {isSubmitting ? "Merging..." : "Merge Profiles"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
