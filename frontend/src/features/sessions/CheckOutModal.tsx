import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Banknote, CheckCircle2, Fingerprint, LogOut, PauseCircle, Smartphone, X } from "lucide-react";
import { biometricService } from "../../services/biometricService";
import { useToast } from "../../context/ToastContext";
import {
  extractApiError,
  formatCurrency,
  formatDurationDisplay,
  formatHMS,
} from "../../utils/format";
import type { PlayingSession, VerificationMode } from "../../types/session";
import { Select } from "../../components/ui/Select";

interface CheckOutModalProps {
  session: PlayingSession | null;
  initialMode?: VerificationMode;
  onClose: () => void;
}

export function CheckOutModal({
  session,
  initialMode = "BIOMETRIC",
  onClose,
}: CheckOutModalProps) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [action, setAction] = useState<"COMPLETE" | "PAUSE">("COMPLETE");
  const [verificationMode, setVerificationMode] = useState<VerificationMode>(initialMode);
  const [deviceCode, setDeviceCode] = useState("DEV-VIRTUAL-SCANNER-01");
  const [templateRef, setTemplateRef] = useState("");
  const [manualFallback, setManualFallback] = useState(initialMode !== "BIOMETRIC");
  const [fallbackReason, setFallbackReason] = useState("");
  const [reason, setReason] = useState("");
  const [collectExtraNow, setCollectExtraNow] = useState(true);
  const [extraMethod, setExtraMethod] = useState<"CASH" | "UPI_GPAY">("CASH");
  const [extraCashConfirm, setExtraCashConfirm] = useState(false);
  const [extraUpiRef, setExtraUpiRef] = useState("");
  const [extraVerifyNow, setExtraVerifyNow] = useState(false);
  const [verifyMessage, setVerifyMessage] = useState<string | null>(null);
  const [verifyFailed, setVerifyFailed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const devicesQuery = useQuery({
    queryKey: ["biometric-devices", "checkout"],
    queryFn: () => biometricService.listDevices(false),
    enabled: Boolean(session),
  });

  const customerIdentitiesQuery = useQuery({
    queryKey: ["biometric-identities", "checkout", session?.customer_id],
    queryFn: () =>
      biometricService.listIdentities({
        customer_id: session?.customer_id,
        status: "ACTIVE",
      }),
    enabled: Boolean(session) && verificationMode === "BIOMETRIC",
  });

  useEffect(() => {
    if (!session) return;
    setAction("COMPLETE");
    setVerificationMode(initialMode);
    setDeviceCode("DEV-VIRTUAL-SCANNER-01");
    setTemplateRef("");
    setManualFallback(initialMode !== "BIOMETRIC");
    setFallbackReason("");
    setReason("");
    setCollectExtraNow(Number(session.additional_charge_due || 0) > 0);
    setExtraMethod("CASH");
    setExtraCashConfirm(false);
    setExtraUpiRef("");
    setExtraVerifyNow(false);
    setVerifyMessage(null);
    setVerifyFailed(false);
    setError(null);
  }, [session, initialMode]);

  const bioCheckOutMutation = useMutation({
    mutationFn: biometricService.biometricCheckOut,
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["attendance"] });
      queryClient.invalidateQueries({ queryKey: ["biometric-events"] });
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      queryClient.invalidateQueries({ queryKey: ["payment-summary"] });
      queryClient.invalidateQueries({ queryKey: ["revenue-report"] });
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      queryClient.invalidateQueries({ queryKey: ["membership-summary"] });
      queryClient.invalidateQueries({ queryKey: ["customer-history"] });
      showToast(
        updated.session_status === "PAUSED"
          ? `Paused ${updated.customer_name}'s session via biometric.`
          : `Checked out ${updated.customer_name} (${formatDurationDisplay(updated.elapsed_seconds)} played).`,
        "success"
      );
      onClose();
    },
    onError: (err) => setError(extractApiError(err, "Biometric checkout failed.")),
  });

  const verifyScanMutation = useMutation({
    mutationFn: biometricService.verifyScan,
    onSuccess: (res) => {
      setVerifyMessage(res.message);
      setVerifyFailed(!res.matched || res.device_offline);
      if (res.device_offline && !fallbackReason) {
        setFallbackReason(`Scanner offline/disconnected (${res.device_code})`);
      }
    },
    onError: (err) => {
      setVerifyFailed(true);
      setError(extractApiError(err, "Biometric verification failed."));
    },
  });

  if (!session) return null;

  const devices = devicesQuery.data ?? [];
  const selectedDevice = devices.find((d) => d.device_code === deviceCode) ?? devices[0] ?? null;
  const scannerOnline = Boolean(
    selectedDevice && selectedDevice.is_active && selectedDevice.status === "ONLINE"
  );
  const isManualOverride = verificationMode !== "BIOMETRIC" || manualFallback;

  const switchToManualOverride = (suggestedReason?: string) => {
    setVerificationMode("MANUAL_STAFF");
    setManualFallback(true);
    if (suggestedReason && !fallbackReason.trim()) {
      setFallbackReason(suggestedReason);
    }
    setError(null);
  };

  const extraDue = Number(session.additional_charge_due || 0);
  const shouldCollectExtra = action === "COMPLETE" && extraDue > 0 && collectExtraNow;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!isManualOverride && !templateRef.trim()) {
      setError("Fingerprint verification is required for normal check-out, or switch to Manual Override.");
      return;
    }
    if (isManualOverride && fallbackReason.trim().length < 3) {
      setError("Manual Staff Override check-out requires a mandatory reason (minimum 3 characters).");
      return;
    }
    if (shouldCollectExtra) {
      if (extraMethod === "CASH" && !extraCashConfirm) {
        setError(`Confirm Cash of ${formatCurrency(extraDue)} collected for additional charges.`);
        return;
      }
      if (extraMethod === "UPI_GPAY" && !extraVerifyNow) {
        setError(`Click 'Confirm UPI Payment Received' for additional charges (${formatCurrency(extraDue)}).`);
        return;
      }
    }
    await bioCheckOutMutation.mutateAsync({
      device_code: selectedDevice?.device_code ?? deviceCode,
      template_reference: isManualOverride ? undefined : templateRef.trim() || undefined,
      session_id: session.id,
      customer_id: session.customer_id,
      action,
      manual_fallback: isManualOverride,
      fallback_reason: isManualOverride ? fallbackReason.trim() : undefined,
      reason: reason.trim() || undefined,
      ...(shouldCollectExtra
        ? {
            additional_payment: {
              amount: extraDue,
              payment_method: extraMethod,
              confirm_cash_collected: extraMethod === "CASH" ? extraCashConfirm : false,
              upi_transaction_ref:
                extraMethod === "UPI_GPAY" && extraUpiRef.trim()
                  ? extraUpiRef.trim()
                  : undefined,
              verify_now: extraMethod === "UPI_GPAY" ? extraVerifyNow : false,
              confirm_upi_received: extraMethod === "UPI_GPAY" ? extraVerifyNow : undefined,
            },
          }
        : {}),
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
            <LogOut className="h-5 w-5 text-[#E52424]" />
            <h2 className="text-base font-bold text-[#171717]">Player Check-Out</h2>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="max-h-[82vh] space-y-4 overflow-y-auto p-6">
          {error ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              <span>{error}</span>
              {!isManualOverride ? (
                <button
                  type="button"
                  onClick={() => switchToManualOverride("Biometric check-out failed at desk")}
                  className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                >
                  Switch to Manual Override
                </button>
              ) : null}
            </div>
          ) : null}

          <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 text-xs">
            <p className="text-sm font-bold text-[#171717]">
              {session.customer_name} ({session.session_code})
            </p>
            <p className="mt-0.5 text-zinc-500">
              {session.sport_name} &middot; {session.booking_reference || "Walk-in"}
            </p>
            <div className="mt-3 grid grid-cols-3 gap-2">
              <div>
                <p className="text-zinc-500">Elapsed</p>
                <p className="font-mono font-bold text-[#171717]">
                  {formatHMS(session.elapsed_seconds)}
                </p>
              </div>
              <div>
                <p className="text-zinc-500">
                  {session.session_mode === "MEMBERSHIP_OPEN" ? "Wallet Left" : "Remaining"}
                </p>
                <p className="font-mono font-bold text-emerald-700">
                  {session.session_mode === "MEMBERSHIP_OPEN"
                    ? session.membership_remaining_display ||
                      formatDurationDisplay(session.membership_remaining_seconds ?? session.remaining_seconds)
                    : formatHMS(session.remaining_seconds)}
                </p>
              </div>
              <div>
                <p className="text-zinc-500">Overtime</p>
                <p className="font-mono font-bold text-rose-600">
                  {formatHMS(session.overtime_seconds)}
                </p>
              </div>
            </div>
            {extraDue > 0 ? (
              <p className="mt-2 font-semibold text-rose-700">
                Additional Overtime Outstanding: {formatCurrency(extraDue)}
                {Number(session.additional_charge_paid) > 0
                  ? ` (Paid ${formatCurrency(session.additional_charge_paid)} of ${formatCurrency(session.additional_charge)})`
                  : ""}
              </p>
            ) : (
              <p className="mt-2 inline-flex items-center gap-1 font-semibold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Within paid allowance / grace period — No additional charges due.
              </p>
            )}
          </div>

          {action === "COMPLETE" && extraDue > 0 ? (
            <div className="space-y-2.5 rounded-xl border border-rose-200 bg-rose-50/70 p-3.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-rose-900">
                  Collect Additional Charges Only: {formatCurrency(extraDue)}
                </span>
                <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold text-rose-900">
                  <input
                    type="checkbox"
                    checked={collectExtraNow}
                    onChange={(e) => setCollectExtraNow(e.target.checked)}
                  />
                  Collect Now
                </label>
              </div>
              {collectExtraNow ? (
                <div className="space-y-2 rounded-lg border border-rose-200 bg-white p-2.5">
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setExtraMethod("CASH")}
                      className={`inline-flex items-center justify-center gap-1 rounded-lg border py-1.5 font-semibold ${
                        extraMethod === "CASH"
                          ? "border-[#E52424] bg-red-50 text-red-700"
                          : "border-zinc-300 text-zinc-600"
                      }`}
                    >
                      <Banknote className="h-3.5 w-3.5" />
                      Cash
                    </button>
                    <button
                      type="button"
                      onClick={() => setExtraMethod("UPI_GPAY")}
                      className={`inline-flex items-center justify-center gap-1 rounded-lg border py-1.5 font-semibold ${
                        extraMethod === "UPI_GPAY"
                          ? "border-[#E52424] bg-red-50 text-red-700"
                          : "border-zinc-300 text-zinc-600"
                      }`}
                    >
                      <Smartphone className="h-3.5 w-3.5" />
                      UPI / GPay
                    </button>
                  </div>
                  {extraMethod === "CASH" ? (
                    <label className="inline-flex cursor-pointer items-center gap-2 font-medium text-emerald-800">
                      <input
                        type="checkbox"
                        checked={extraCashConfirm}
                        onChange={(e) => setExtraCashConfirm(e.target.checked)}
                      />
                      Confirm Cash ({formatCurrency(extraDue)}) received at counter
                    </label>
                  ) : (
                    <div className="space-y-2">
                      <input
                        type="text"
                        value={extraUpiRef}
                        onChange={(e) => setExtraUpiRef(e.target.value)}
                        placeholder="UTR / Transaction Ref (Optional)"
                        className="w-full rounded-lg border border-zinc-300 px-2.5 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => setExtraVerifyNow((prev) => !prev)}
                        className={`inline-flex w-full items-center justify-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold ${
                          extraVerifyNow
                            ? "border-emerald-600 bg-emerald-600 text-white"
                            : "border-zinc-300 bg-white text-[#171717] hover:bg-zinc-50"
                        }`}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {extraVerifyNow
                          ? `UPI Payment Confirmed (${formatCurrency(extraDue)} PAID)`
                          : "Confirm UPI Payment Received"}
                      </button>
                    </div>
                  )}
                </div>
              ) : null}
            </div>
          ) : null}

          <div className="space-y-2">
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[#E5E7EB] p-3 hover:bg-zinc-50">
              <input
                type="radio"
                name="checkout-action"
                checked={action === "COMPLETE"}
                onChange={() => setAction("COMPLETE")}
                className="mt-1"
              />
              <div>
                <p className="text-sm font-semibold text-[#171717]">Complete Session (Final Exit)</p>
                <p className="text-xs text-zinc-500">
                  Finalizes playing time, calculates overtime, and frees facility occupancy.
                </p>
              </div>
            </label>

            {session.session_status !== "PAUSED" ? (
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-[#E5E7EB] p-3 hover:bg-zinc-50">
                <input
                  type="radio"
                  name="checkout-action"
                  checked={action === "PAUSE"}
                  onChange={() => setAction("PAUSE")}
                  className="mt-1"
                />
                <div>
                  <div className="flex items-center gap-1.5 text-sm font-semibold text-[#171717]">
                    <PauseCircle className="h-4 w-4 text-amber-600" />
                    <span>Pause Session (Temporary Exit)</span>
                  </div>
                  <p className="text-xs text-zinc-500">
                    Stops timer, frees occupancy, and preserves remaining playing minutes for re-entry.
                  </p>
                </div>
              </label>
            ) : null}
          </div>

          <div className="space-y-3 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-700">
                <Fingerprint className="h-4 w-4 text-[#E52424]" />
                Verification Method
              </span>
              <Select
                value={isManualOverride ? "MANUAL_STAFF" : "BIOMETRIC"}
                onChange={(e) => {
                  const next = e.target.value as VerificationMode;
                  setVerificationMode(next);
                  setManualFallback(next !== "BIOMETRIC");
                  setError(null);
                }}
                className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1 text-xs font-medium"
              >
                <option value="BIOMETRIC">Biometric Fingerprint (Primary)</option>
                <option value="MANUAL_STAFF">Manual Staff Override (Backup)</option>
              </Select>
            </div>

            {!isManualOverride ? (
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Select
                    value={selectedDevice?.device_code ?? deviceCode}
                    onChange={(e) => setDeviceCode(e.target.value)}
                    className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    {devices.map((d) => (
                      <option key={d.id} value={d.device_code}>
                        {d.device_code} ({d.status})
                      </option>
                    ))}
                    {devices.length === 0 ? (
                      <option value="DEV-VIRTUAL-SCANNER-01">DEV-VIRTUAL-SCANNER-01</option>
                    ) : null}
                  </Select>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                      scannerOnline
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-rose-100 text-rose-800"
                    }`}
                  >
                    {scannerOnline ? "Connected" : `Offline (${selectedDevice?.status ?? "N/A"})`}
                  </span>
                </div>

                {!devicesQuery.isLoading && !scannerOnline ? (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    <span>Scanner disconnected. Use Manual Override to check out safely.</span>
                    <button
                      type="button"
                      onClick={() =>
                        switchToManualOverride(
                          `Scanner disconnected (${selectedDevice?.device_code ?? deviceCode})`
                        )
                      }
                      className="rounded-md bg-amber-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-amber-700"
                    >
                      Manual Override
                    </button>
                  </div>
                ) : null}

                <div className="space-y-1.5">
                  {(customerIdentitiesQuery.data ?? []).length > 0 ? (
                    <Select
                      value=""
                      onChange={(e) => {
                        if (e.target.value) setTemplateRef(e.target.value);
                      }}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      <option value="">Select enrolled template for {session.customer_name}...</option>
                      {(customerIdentitiesQuery.data ?? []).map((idRec) => (
                        <option key={idRec.id} value={idRec.template_reference}>
                          {idRec.finger_label} &middot; {idRec.template_reference}
                        </option>
                      ))}
                    </Select>
                  ) : null}
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={templateRef}
                      onChange={(e) => {
                        setTemplateRef(e.target.value);
                        setVerifyFailed(false);
                      }}
                      placeholder="Template reference (e.g., MOCK-TPL-...)"
                      className="flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 font-mono text-xs"
                    />
                    <button
                      type="button"
                      disabled={!templateRef.trim() || verifyScanMutation.isPending}
                      onClick={() =>
                        verifyScanMutation.mutate({
                          device_code: selectedDevice?.device_code ?? deviceCode,
                          template_reference: templateRef.trim(),
                        })
                      }
                      className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-100 disabled:opacity-50"
                    >
                      {verifyScanMutation.isPending ? "..." : "Verify"}
                    </button>
                  </div>
                  {verifyMessage ? (
                    <div
                      className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs ${
                        verifyFailed
                          ? "border-rose-200 bg-rose-50 text-rose-900"
                          : "border-emerald-200 bg-emerald-50 text-emerald-900"
                      }`}
                    >
                      <span>{verifyMessage}</span>
                      {verifyFailed ? (
                        <button
                          type="button"
                          onClick={() => switchToManualOverride("Fingerprint match failed at exit")}
                          className="rounded bg-amber-600 px-2 py-0.5 text-[11px] font-semibold text-white"
                        >
                          Manual Override
                        </button>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </div>
            ) : (
              <div className="space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-3">
                <div className="flex items-start gap-2 text-xs text-amber-950">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
                  <span>
                    <strong>MANUAL OVERRIDE:</strong> Tagged under your staff ID with mandatory
                    reason.
                  </span>
                </div>
                <input
                  type="text"
                  required
                  value={fallbackReason}
                  onChange={(e) => setFallbackReason(e.target.value)}
                  placeholder="Mandatory reason for manual check-out override..."
                  className="w-full rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs"
                />
                <div className="flex flex-wrap gap-1">
                  {["Scanner disconnected", "Capture failed", "Match failed"].map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setFallbackReason(preset)}
                      className="rounded border border-amber-300 bg-white px-2 py-0.5 text-[10px] font-medium text-amber-900 hover:bg-amber-100"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-zinc-500">Reason / Notes</label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Optional exit note..."
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[#E5E7EB] pt-4">
            <button type="button" onClick={onClose} className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700">
              Cancel
            </button>
            <button
              type="submit"
              disabled={bioCheckOutMutation.isPending}
              className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {bioCheckOutMutation.isPending
                ? "Processing..."
                : action === "PAUSE"
                  ? "Pause & Exit"
                  : "Complete Check-Out"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
