import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Award, Fingerprint, LogIn, ShieldAlert, X } from "lucide-react";
import { billingService } from "../../services/billingService";
import { biometricService } from "../../services/biometricService";
import { bookingService } from "../../services/bookingService";
import { sessionService } from "../../services/sessionService";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import {
  extractApiError,
  formatCurrency,
  formatDurationDisplay,
  formatMinutesAsHours,
} from "../../utils/format";
import type { PlayingSession, VerificationMode } from "../../types/session";
import { Select } from "../../components/ui/Select";

interface CheckInModalProps {
  open: boolean;
  initialMode?: VerificationMode;
  onClose: () => void;
  onCheckedIn?: (session: PlayingSession) => void;
}

export function CheckInModal({
  open,
  initialMode = "BIOMETRIC",
  onClose,
  onCheckedIn,
}: CheckInModalProps) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [lookupSearch, setLookupSearch] = useState("");
  const [selectedParticipantId, setSelectedParticipantId] = useState("");
  const [selectedMembershipId, setSelectedMembershipId] = useState("");
  const [useMembershipForBooking, setUseMembershipForBooking] = useState(false);
  const [verificationMode, setVerificationMode] = useState<VerificationMode>(initialMode);
  const [biometricToken, setBiometricToken] = useState("");
  const [selectedDeviceCode, setSelectedDeviceCode] = useState("DEV-VIRTUAL-SCANNER-01");
  const [manualFallback, setManualFallback] = useState(initialMode !== "BIOMETRIC");
  const [fallbackReason, setFallbackReason] = useState("");
  const [verifyMessage, setVerifyMessage] = useState<string | null>(null);
  const [verifyFailed, setVerifyFailed] = useState(false);
  const [capacityOverride, setCapacityOverride] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");
  const [paymentOverride, setPaymentOverride] = useState(false);
  const [paymentOverrideReason, setPaymentOverrideReason] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const devicesQuery = useQuery({
    queryKey: ["biometric-devices", "active-checkin"],
    queryFn: () => biometricService.listDevices(false),
    enabled: open,
  });

  const identitiesQuery = useQuery({
    queryKey: ["biometric-identities", "active-checkin"],
    queryFn: () => biometricService.listIdentities({ status: "ACTIVE", limit: 50 }),
    enabled: open && verificationMode === "BIOMETRIC",
  });

  const bookingsQuery = useQuery({
    queryKey: ["bookings", "pending-checkin", lookupSearch],
    queryFn: () => bookingService.listBookings({ search: lookupSearch.trim() || undefined }),
    enabled: open,
  });

  const activeSessionsQuery = useQuery({
    queryKey: ["sessions", "active"],
    queryFn: sessionService.getActiveSessions,
    enabled: open,
  });

  const activeMembershipsQuery = useQuery({
    queryKey: ["memberships", "active-checkin", lookupSearch],
    queryFn: () =>
      billingService.listMemberships({
        status: "ACTIVE",
        search: lookupSearch.trim() || undefined,
        limit: 25,
      }),
    enabled: open,
  });

  useEffect(() => {
    if (!open) return;
    setLookupSearch("");
    setSelectedParticipantId("");
    setSelectedMembershipId("");
    setUseMembershipForBooking(false);
    setVerificationMode(initialMode);
    setBiometricToken("");
    setSelectedDeviceCode("DEV-VIRTUAL-SCANNER-01");
    setManualFallback(initialMode !== "BIOMETRIC");
    setFallbackReason("");
    setVerifyMessage(null);
    setVerifyFailed(false);
    setCapacityOverride(false);
    setOverrideReason("");
    setPaymentOverride(false);
    setPaymentOverrideReason("");
    setNotes("");
    setError(null);
  }, [open, initialMode]);

  const bioCheckInMutation = useMutation({
    mutationFn: biometricService.biometricCheckIn,
    onSuccess: (session) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["attendance"] });
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      queryClient.invalidateQueries({ queryKey: ["biometric-events"] });
      showToast(`Checked in ${session.customer_name} (${session.session_code}).`, "success");
      onCheckedIn?.(session);
      onClose();
    },
    onError: (err) => setError(extractApiError(err, "Biometric check-in failed.")),
  });

  const verifyPreviewMutation = useMutation({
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

  if (!open) return null;

  const devices = devicesQuery.data ?? [];
  const selectedDevice = devices.find((d) => d.device_code === selectedDeviceCode) ?? devices[0] ?? null;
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

  const pendingParticipants = (bookingsQuery.data ?? [])
    .filter((b) => b.booking_status !== "CANCELLED" && b.booking_status !== "COMPLETED")
    .flatMap((b) =>
      b.participants
        .filter((p) => p.participant_status === "PENDING")
        .map((p) => ({
          participantId: p.id,
          bookingRef: b.booking_reference,
          sportId: b.sport.id,
          sportName: b.sport.name,
          customerId: p.customer_id,
          customerName: p.customer_name,
          customerCode: p.customer_code,
          mobile: p.mobile_number,
          minutes: p.allocated_minutes,
          paymentStatus: p.payment_status,
          balanceDue: Number(p.balance_due),
          bookingPaymentStatus: b.payment_status,
          adminPaymentException: b.admin_payment_exception,
          pendingUpiAmount: Number(b.pending_upi_amount),
        }))
    );

  const activeMemberships = activeMembershipsQuery.data ?? [];
  const selectedParticipantObj = pendingParticipants.find(
    (p) => p.participantId === selectedParticipantId
  );
  const matchingParticipantMemberships = selectedParticipantObj
    ? activeMemberships.filter(
        (m) =>
          m.customer_id === selectedParticipantObj.customerId &&
          m.sport_id === selectedParticipantObj.sportId &&
          (m.total_remaining_seconds ??
            (m.remaining_seconds ?? m.remaining_minutes * 60) +
              (m.grace_remaining_seconds ?? 0)) > 0
      )
    : [];

  const pausedSessions = (activeSessionsQuery.data?.sessions ?? []).filter(
    (s) => s.session_status === "PAUSED"
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!isManualOverride && !biometricToken.trim()) {
      setError("Fingerprint scan / enrolled biometric template is required for standard check-in.");
      return;
    }
    if (isManualOverride && fallbackReason.trim().length < 3) {
      setError("Manual Staff Override requires a mandatory reason (minimum 3 characters).");
      return;
    }
    if (isManualOverride && !selectedParticipantId) {
      setError(
        "Manual Staff Override requires selecting a customer's pending booking, membership wallet, or paused session."
      );
      return;
    }
    if (capacityOverride && overrideReason.trim().length < 3) {
      setError("Capacity override requires a mandatory reason.");
      return;
    }
    if (paymentOverride && paymentOverrideReason.trim().length < 3) {
      setError("Admin payment exception requires a mandatory reason.");
      return;
    }

    const isPaused = selectedParticipantId.startsWith("PAUSED:");
    const isMembership = selectedParticipantId.startsWith("MEMBERSHIP:");
    const pausedCustomerId = isPaused ? selectedParticipantId.replace("PAUSED:", "") : undefined;
    const chosenMembershipId = isMembership
      ? selectedParticipantId.replace("MEMBERSHIP:", "")
      : useMembershipForBooking
        ? selectedMembershipId || matchingParticipantMemberships[0]?.id
        : undefined;
    const chosenMembership = isMembership
      ? activeMemberships.find((m) => m.id === chosenMembershipId)
      : undefined;

    await bioCheckInMutation.mutateAsync({
      device_code: selectedDevice?.device_code ?? selectedDeviceCode,
      template_reference: isManualOverride ? undefined : biometricToken.trim() || undefined,
      customer_id: pausedCustomerId ?? chosenMembership?.customer_id,
      booking_participant_id:
        !isMembership && !isPaused && selectedParticipantId ? selectedParticipantId : undefined,
      sport_id: chosenMembership?.sport_id,
      use_membership: isMembership || useMembershipForBooking,
      customer_membership_id: chosenMembershipId,
      manual_fallback: isManualOverride,
      fallback_reason: isManualOverride ? fallbackReason.trim() : undefined,
      capacity_override: capacityOverride,
      capacity_override_reason: capacityOverride ? overrideReason.trim() : undefined,
      payment_override: paymentOverride,
      payment_override_reason: paymentOverride ? paymentOverrideReason.trim() : undefined,
      notes: notes.trim() || undefined,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <LogIn className="h-5 w-5 text-[#E52424]" />
            <div>
              <h2 className="text-base font-bold text-[#171717]">Player Check-In / Re-Entry</h2>
              <p className="text-xs text-zinc-500">
                Starts independent server timer &amp; increments sport occupancy atomically
              </p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-6">
          {error ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
              {!isManualOverride ? (
                <button
                  type="button"
                  onClick={() => switchToManualOverride("Biometric verification failed at desk")}
                  className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                >
                  Switch to Manual Override
                </button>
              ) : null}
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold uppercase text-zinc-500">
                Verification Method
              </label>
              <Select
                value={isManualOverride ? "MANUAL_STAFF" : "BIOMETRIC"}
                onChange={(e) => {
                  const next = e.target.value as VerificationMode;
                  setVerificationMode(next);
                  setManualFallback(next !== "BIOMETRIC");
                  setError(null);
                }}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm font-medium"
              >
                <option value="BIOMETRIC">Biometric Verification (Primary)</option>
                <option value="MANUAL_STAFF">Manual Staff Override (Backup Only)</option>
              </Select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-zinc-500">
                Search Booking / Customer
              </label>
              <input
                type="text"
                value={lookupSearch}
                onChange={(e) => setLookupSearch(e.target.value)}
                placeholder="BK-2026-..., name, mobile, CUST-..."
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          {!isManualOverride ? (
            <div className="space-y-3 rounded-xl border border-red-200 bg-red-50/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-semibold text-red-900">
                  <Fingerprint className="h-4 w-4 text-[#E52424]" />
                  <span>Biometric Scanner Verification</span>
                </div>
                {devicesQuery.isLoading ? (
                  <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[11px] font-semibold text-zinc-600">
                    Checking Scanner...
                  </span>
                ) : scannerOnline ? (
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                    Scanner Connected ({selectedDevice?.status})
                  </span>
                ) : (
                  <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-semibold text-rose-800">
                    Scanner Disconnected ({selectedDevice?.status ?? "UNAVAILABLE"})
                  </span>
                )}
              </div>

              {!devicesQuery.isLoading && !scannerOnline ? (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                  <span>
                    Scanner unreachable
                    {selectedDevice?.last_error_message
                      ? `: ${selectedDevice.last_error_message}`
                      : ". Normal biometric check-in requires an online scanner."}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      switchToManualOverride(
                        `Scanner disconnected (${selectedDevice?.device_code ?? selectedDeviceCode})`
                      )
                    }
                    className="rounded-lg bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-amber-700"
                  >
                    Switch to Manual Override
                  </button>
                </div>
              ) : null}

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <Select
                  value={selectedDevice?.device_code ?? selectedDeviceCode}
                  onChange={(e) => setSelectedDeviceCode(e.target.value)}
                  className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs"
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

                <Select
                  value=""
                  onChange={(e) => {
                    if (e.target.value) setBiometricToken(e.target.value);
                  }}
                  className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs"
                >
                  <option value="">Quick-pick enrolled template...</option>
                  {(identitiesQuery.data ?? []).map((idRec) => (
                    <option key={idRec.id} value={idRec.template_reference}>
                      {idRec.customer_name} ({idRec.finger_label})
                    </option>
                  ))}
                </Select>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={biometricToken}
                  onChange={(e) => {
                    setBiometricToken(e.target.value);
                    setVerifyFailed(false);
                  }}
                  placeholder="Scan fingerprint / template reference (e.g., MOCK-TPL-...)"
                  className="flex-1 rounded-lg border border-red-200 bg-white px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  disabled={!biometricToken.trim() || verifyPreviewMutation.isPending}
                  onClick={() =>
                    verifyPreviewMutation.mutate({
                      device_code: selectedDevice?.device_code ?? selectedDeviceCode,
                      template_reference: biometricToken.trim(),
                    })
                  }
                  className="rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
                >
                  {verifyPreviewMutation.isPending ? "Verifying..." : "Verify Scan"}
                </button>
              </div>

              {verifyMessage ? (
                <div
                  className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
                    verifyFailed
                      ? "border-rose-200 bg-rose-50 text-rose-900"
                      : "border-emerald-200 bg-emerald-50 text-emerald-900"
                  }`}
                >
                  <span>{verifyMessage}</span>
                  {verifyFailed ? (
                    <button
                      type="button"
                      onClick={() =>
                        switchToManualOverride("Fingerprint match/capture failed on scanner")
                      }
                      className="rounded-lg bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-amber-700"
                    >
                      Use Manual Override
                    </button>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : (
            <div className="space-y-3 rounded-xl border border-amber-300 bg-amber-50 p-4">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <div className="text-xs text-amber-950">
                  <p className="font-bold uppercase tracking-wide text-amber-900">
                    Manual Override Active (Controlled Backup)
                  </p>
                  <p className="mt-0.5 text-amber-800">
                    Use only if the scanner is disconnected, capture failed, or matching failed.
                    This check-in will be tagged <strong>MANUAL OVERRIDE</strong> under your staff
                    account.
                  </p>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-amber-950">
                  Mandatory Override Reason *
                </label>
                <input
                  type="text"
                  required
                  value={fallbackReason}
                  onChange={(e) => setFallbackReason(e.target.value)}
                  placeholder="e.g., Scanner disconnected, fingerprint capture failed, match failed..."
                  className="mt-1 w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs text-[#171717]"
                />
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {[
                    "Scanner disconnected",
                    "Fingerprint capture failed",
                    "Fingerprint match failed",
                    "Biometric bridge error",
                  ].map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setFallbackReason(preset)}
                      className="rounded-md border border-amber-300 bg-white px-2 py-0.5 text-[11px] font-medium text-amber-900 hover:bg-amber-100"
                    >
                      {preset}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {pausedSessions.length > 0 ? (
            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase text-amber-700">
                Paused Sessions Ready to Resume ({pausedSessions.length})
              </p>
              <div className="max-h-32 space-y-1.5 overflow-y-auto rounded-xl border border-amber-200 bg-amber-50/50 p-2">
                {pausedSessions.map((s) => {
                  const value = `PAUSED:${s.customer_id}`;
                  return (
                    <label
                      key={s.id}
                      className={`flex cursor-pointer items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                        selectedParticipantId === value
                          ? "border-red-500 bg-red-50"
                          : "border-amber-200 bg-white"
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <input
                          type="radio"
                          name="checkin-target"
                          checked={selectedParticipantId === value}
                          onChange={() => setSelectedParticipantId(value)}
                        />
                        <div>
                          <p className="font-semibold text-[#171717]">
                            {s.customer_name} ({s.session_code})
                          </p>
                          <p className="text-zinc-500">
                            {s.sport_name} &middot;{" "}
                            {s.session_mode === "MEMBERSHIP_OPEN"
                              ? `${s.membership_remaining_display || formatDurationDisplay(s.remaining_seconds)} wallet`
                              : `${formatMinutesAsHours(Math.floor(s.remaining_seconds / 60))} remaining`}
                          </p>
                        </div>
                      </div>
                      <span className="rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-800">
                        Resume
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>
          ) : null}

          <div>
            <p className="mb-1.5 text-xs font-semibold uppercase text-zinc-500">
              Pending Booking Participants ({pendingParticipants.length})
            </p>
            {bookingsQuery.isLoading ? (
              <p className="text-xs text-zinc-500">Loading eligible booking participants...</p>
            ) : pendingParticipants.length === 0 ? (
              <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-center text-xs text-zinc-500">
                No pending booking participants matched. Create a booking first or use Biometric token lookup.
              </p>
            ) : (
              <div className="max-h-48 space-y-1.5 overflow-y-auto rounded-xl border border-[#E5E7EB] p-2">
                {pendingParticipants.map((item) => (
                  <label
                    key={item.participantId}
                    className={`flex cursor-pointer items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                      selectedParticipantId === item.participantId
                        ? "border-red-500 bg-red-50"
                        : "border-zinc-100 bg-zinc-50 hover:bg-zinc-100"
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <input
                        type="radio"
                        name="checkin-target"
                        checked={selectedParticipantId === item.participantId}
                        onChange={() => setSelectedParticipantId(item.participantId)}
                      />
                      <div>
                        <p className="font-semibold text-[#171717]">
                          {item.customerName} ({item.customerCode})
                        </p>
                        <p className="text-zinc-500">
                          {item.bookingRef} &middot; {item.sportName} &middot; {item.mobile}
                        </p>
                      </div>
                    </div>
                      <div className="text-right">
                        <span className="font-semibold text-red-700">
                          {formatMinutesAsHours(item.minutes)}
                        </span>
                        <p
                          className={`text-[10px] font-bold ${
                            item.paymentStatus === "PAID" || item.adminPaymentException
                              ? "text-emerald-700"
                              : "text-amber-700"
                          }`}
                        >
                          {item.adminPaymentException
                            ? "Admin Exception"
                            : item.paymentStatus === "PAID"
                              ? "Paid"
                              : `Due ${formatCurrency(item.balanceDue)}`}
                        </p>
                      </div>
                    </label>
                  ))}
                </div>
              )}
            </div>

          {selectedParticipantObj &&
          selectedParticipantObj.balanceDue > 0 &&
          !selectedParticipantObj.adminPaymentException &&
          !useMembershipForBooking ? (
            <div className="space-y-2 rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950">
              <p className="font-semibold">
                {selectedParticipantObj.pendingUpiAmount > 0
                  ? "UPI verification (UTR) is still PENDING on this booking. Verify the UPI transaction in Payments before check-in."
                  : `Outstanding balance (${formatCurrency(selectedParticipantObj.balanceDue)}) must be settled before check-in.`}
              </p>
              {user?.role.name === "ADMIN" ? (
                <div className="space-y-1.5">
                  <label className="inline-flex cursor-pointer items-center gap-2 font-semibold text-amber-900">
                    <input
                      type="checkbox"
                      checked={paymentOverride}
                      onChange={(e) => setPaymentOverride(e.target.checked)}
                    />
                    Admin Payment Exception Override (Allow check-in without full settlement)
                  </label>
                  {paymentOverride ? (
                    <input
                      type="text"
                      value={paymentOverrideReason}
                      onChange={(e) => setPaymentOverrideReason(e.target.value)}
                      placeholder="Mandatory payment exception reason..."
                      className="w-full rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs"
                    />
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}

          {matchingParticipantMemberships.length > 0 ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-emerald-900">
                <input
                  type="checkbox"
                  checked={useMembershipForBooking}
                  onChange={(e) => {
                    setUseMembershipForBooking(e.target.checked);
                    if (e.target.checked && !selectedMembershipId) {
                      setSelectedMembershipId(matchingParticipantMemberships[0].id);
                    }
                  }}
                  className="h-4 w-4 rounded border-emerald-300 text-emerald-600"
                />
                <Award className="h-4 w-4 text-emerald-600" />
                Deduct play time from customer&apos;s active {selectedParticipantObj?.sportName}{" "}
                membership
              </label>
              {useMembershipForBooking ? (
                <Select
                  value={selectedMembershipId || matchingParticipantMemberships[0].id}
                  onChange={(e) => setSelectedMembershipId(e.target.value)}
                  className="mt-2 w-full rounded-lg border border-emerald-200 bg-white px-3 py-1.5 text-xs"
                >
                  {matchingParticipantMemberships.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.plan_name} ({m.total_remaining_hours_display ?? m.remaining_hours_display} remaining)
                    </option>
                  ))}
                </Select>
              ) : null}
            </div>
          ) : null}

          {activeMemberships.length > 0 ? (
            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase text-emerald-700">
                Walk-In Membership Check-In ({activeMemberships.length} Active Wallets)
              </p>
              <div className="max-h-36 space-y-1.5 overflow-y-auto rounded-xl border border-emerald-200 bg-emerald-50/40 p-2">
                {activeMemberships.map((m) => {
                  const value = `MEMBERSHIP:${m.id}`;
                  return (
                    <label
                      key={m.id}
                      className={`flex cursor-pointer items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                        selectedParticipantId === value
                          ? "border-red-500 bg-red-50"
                          : "border-emerald-200 bg-white"
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <input
                          type="radio"
                          name="checkin-target"
                          checked={selectedParticipantId === value}
                          onChange={() => {
                            setSelectedParticipantId(value);
                            setUseMembershipForBooking(false);
                          }}
                        />
                        <div>
                          <p className="font-semibold text-[#171717]">
                            {m.customer_name} ({m.customer_code})
                          </p>
                          <p className="text-zinc-500">
                            {m.sport_name} &middot; {m.plan_name}
                          </p>
                        </div>
                      </div>
                      <span className="font-semibold text-emerald-700">
                        {m.total_remaining_hours_display ?? m.remaining_hours_display}
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>
          ) : null}

          {user?.role.name === "ADMIN" ? (
            <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-3.5">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-zinc-800">
                <input
                  type="checkbox"
                  checked={capacityOverride}
                  onChange={(e) => setCapacityOverride(e.target.checked)}
                  className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
                />
                <ShieldAlert className="h-4 w-4 text-amber-600" />
                Admin Capacity Override (Admit even if sport capacity is full)
              </label>
              {capacityOverride ? (
                <input
                  type="text"
                  required
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="Mandatory override reason for audit log..."
                  className="mt-2 w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs"
                />
              ) : null}
            </div>
          ) : null}

          <div>
            <label className="block text-xs font-semibold uppercase text-zinc-500">Notes (Optional)</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Entry remarks..."
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[#E5E7EB] pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={bioCheckInMutation.isPending}
              className="rounded-xl bg-[#E52424] px-5 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {bioCheckInMutation.isPending
                ? "Checking In..."
                : "Confirm Check-In"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
