import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Wrench, X } from "lucide-react";
import { sessionService } from "../../services/sessionService";
import { useToast } from "../../context/ToastContext";
import { extractApiError } from "../../utils/format";
import type { CorrectionType, PlayingSession } from "../../types/session";
import { Select } from "../../components/ui/Select";

interface ManualCorrectionModalProps {
  session: PlayingSession | null;
  onClose: () => void;
}

export function ManualCorrectionModal({ session, onClose }: ManualCorrectionModalProps) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [correctionType, setCorrectionType] = useState<CorrectionType>("CORRECT_CHECK_OUT");
  const [timestampLocal, setTimestampLocal] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    setCorrectionType(session.session_status === "COMPLETED" ? "CORRECT_CHECK_OUT" : "CORRECT_CHECK_IN");
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    setTimestampLocal(
      `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`
    );
    setReason("");
    setError(null);
  }, [session]);

  const correctionMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Parameters<typeof sessionService.correctSession>[1] }) =>
      sessionService.correctSession(id, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      queryClient.invalidateQueries({ queryKey: ["attendance"] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      showToast(`Applied manual correction to ${updated.session_code}.`, "success");
      onClose();
    },
    onError: (err) => setError(extractApiError(err, "Manual correction failed.")),
  });

  if (!session) return null;

  const needsTimestamp =
    correctionType === "CORRECT_CHECK_IN" || correctionType === "CORRECT_CHECK_OUT";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (reason.trim().length < 3) {
      setError("A mandatory correction reason (min 3 characters) is required.");
      return;
    }

    let correctedIso: string | undefined;
    if (needsTimestamp) {
      if (!timestampLocal) {
        setError("Select a corrected timestamp.");
        return;
      }
      correctedIso = `${timestampLocal}:00+05:30`;
    }

    await correctionMutation.mutateAsync({
      id: session.id,
      payload: {
        correction_type: correctionType,
        corrected_timestamp: correctedIso,
        reason: reason.trim(),
      },
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <Wrench className="h-5 w-5 text-[#E52424]" />
            <h2 className="text-base font-bold text-[#171717]">Manual Attendance Correction</h2>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          <p className="text-xs text-[#525252]">
            Correcting <span className="font-semibold text-[#171717]">{session.customer_name}</span> (
            {session.session_code}). All original attendance logs are preserved and an audit entry is
            added.
          </p>

          {error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          ) : null}

          <div>
            <label className="block text-sm font-medium text-zinc-700">Correction Action</label>
            <Select
              value={correctionType}
              onChange={(e) => setCorrectionType(e.target.value as CorrectionType)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="CORRECT_CHECK_OUT">Correct / Record Missed Check-Out</option>
              <option value="CORRECT_CHECK_IN">Correct Check-In Timestamp</option>
              <option value="FORCE_PAUSE">Force Pause Active Session</option>
              <option value="FORCE_RESUME">Force Resume Paused Session</option>
              <option value="CANCEL_MISTAKEN_CHECK_IN">Cancel Mistaken Check-In</option>
            </Select>
          </div>

          {needsTimestamp ? (
            <div>
              <label className="block text-sm font-medium text-zinc-700">
                Corrected Timestamp (Asia/Kolkata IST)
              </label>
              <input
                type="datetime-local"
                required
                value={timestampLocal}
                onChange={(e) => setTimestampLocal(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          ) : null}

          <div>
            <label className="block text-sm font-medium text-zinc-700">
              Mandatory Reason (Recorded in Audit &amp; Attendance Log)
            </label>
            <textarea
              rows={2}
              required
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g., Player exited at 7:00 PM during scanner offline window"
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[#E5E7EB] pt-4">
            <button type="button" onClick={onClose} className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700">
              Cancel
            </button>
            <button
              type="submit"
              disabled={correctionMutation.isPending}
              className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {correctionMutation.isPending ? "Applying..." : "Apply Correction"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
