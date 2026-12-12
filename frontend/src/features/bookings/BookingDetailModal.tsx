import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Banknote, Plus, Receipt, Smartphone, Trash2, X, XCircle } from "lucide-react";
import { billingService } from "../../services/billingService";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { useToast } from "../../context/ToastContext";
import {
  extractApiError,
  formatCurrency,
  formatDate,
  formatDateTime,
  formatMinutesAsHours,
} from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { Select } from "../../components/ui/Select";

interface BookingDetailModalProps {
  bookingId: string | null;
  onClose: () => void;
}

export function BookingDetailModal({ bookingId, onClose }: BookingDetailModalProps) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [addSearch, setAddSearch] = useState("");
  const [selectedCustomerId, setSelectedCustomerId] = useState("");
  const [addMinutes, setAddMinutes] = useState(120);
  const [cancelConfirmOpen, setCancelConfirmOpen] = useState(false);

  // Outstanding booking/participant balance collection state
  const [collectParticipantId, setCollectParticipantId] = useState("");
  const [collectMethod, setCollectMethod] = useState<"CASH" | "UPI_GPAY">("CASH");
  const [collectAmount, setCollectAmount] = useState("");
  const [collectUpiRef, setCollectUpiRef] = useState("");

  const bookingQuery = useQuery({
    queryKey: ["booking-detail", bookingId],
    queryFn: () => bookingService.getBooking(bookingId!),
    enabled: Boolean(bookingId),
  });

  const bookingPaymentsQuery = useQuery({
    queryKey: ["payments", "booking-detail", bookingId],
    queryFn: () => billingService.listPayments({ booking_id: bookingId! }),
    enabled: Boolean(bookingId),
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "add-participant", addSearch],
    queryFn: () =>
      customerService.listCustomers({
        search: addSearch.trim() || undefined,
        status: "ACTIVE",
      }),
    enabled: Boolean(bookingId),
  });

  const addParticipantMutation = useMutation({
    mutationFn: (payload: { customer_id: string; allocated_minutes: number }) =>
      bookingService.addParticipant(bookingId!, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["booking-detail", bookingId] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      showToast("Participant added to booking.", "success");
      setSelectedCustomerId("");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const removeParticipantMutation = useMutation({
    mutationFn: (participantId: string) =>
      bookingService.removeParticipant(bookingId!, participantId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["booking-detail", bookingId] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      showToast("Participant removed.", "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const updateDurationMutation = useMutation({
    mutationFn: ({ participantId, minutes }: { participantId: string; minutes: number }) =>
      bookingService.updateBooking(bookingId!, {
        participant_updates: [{ participant_id: participantId, allocated_minutes: minutes }],
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["booking-detail", bookingId] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      showToast("Participant playing duration updated.", "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const cancelMutation = useMutation({
    mutationFn: () => bookingService.cancelBooking(bookingId!, "Cancelled by staff/admin"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["booking-detail", bookingId] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      showToast("Booking cancelled.", "success");
      setCancelConfirmOpen(false);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const collectPaymentMutation = useMutation({
    mutationFn: billingService.createPayment,
    onSuccess: (p) => {
      queryClient.invalidateQueries({ queryKey: ["booking-detail", bookingId] });
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      queryClient.invalidateQueries({ queryKey: ["payment-summary"] });
      queryClient.invalidateQueries({ queryKey: ["revenue-report"] });
      showToast(
        p.payment_status === "PAID"
          ? `Collected ${formatCurrency(p.amount)} (${p.receipt_number}).`
          : `Recorded pending UPI (${p.receipt_number}). Verify UTR before check-in.`,
        "success"
      );
      setCollectAmount("");
      setCollectUpiRef("");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  if (!bookingId) return null;

  const booking = bookingQuery.data;
  const isModifiable =
    booking && booking.booking_status !== "CANCELLED" && booking.booking_status !== "COMPLETED";
  const existingCustomerIds = new Set(booking?.participants.map((p) => p.customer_id) ?? []);
  const addableCustomers = (customersQuery.data ?? []).filter(
    (c) => !existingCustomerIds.has(c.id)
  );

  return (
    <>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        role="dialog"
        aria-modal="true"
      >
        <div className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
            <div>
              <h2 className="text-base font-bold text-[#171717]">
                {booking ? booking.booking_reference : "Booking Details"}
              </h2>
              <p className="text-xs text-zinc-500">
                Shared-facility booking &middot; Independent participant playing allowances
              </p>
            </div>
            <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100">
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto p-6">
            {bookingQuery.isLoading ? (
              <p className="text-sm text-zinc-500">Loading booking details...</p>
            ) : bookingQuery.isError ? (
              <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
                {extractApiError(bookingQuery.error)}
              </div>
            ) : booking ? (
              <>
                <div className="grid grid-cols-1 gap-4 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 sm:grid-cols-3">
                  <div>
                    <p className="text-xs text-zinc-500">Primary Contact</p>
                    <p className="mt-0.5 text-sm font-bold text-[#171717]">
                      {booking.primary_customer.full_name}
                    </p>
                    <p className="text-xs text-zinc-500">
                      {booking.primary_customer.mobile_number} &middot;{" "}
                      {booking.primary_customer.customer_code}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-zinc-500">Sport &amp; Date</p>
                    <p className="mt-0.5 text-sm font-bold text-[#171717]">
                      {booking.sport.name} ({booking.booking_type})
                    </p>
                    <p className="text-xs text-zinc-500">
                      {formatDate(booking.booking_date)} &middot; Created{" "}
                      {formatDateTime(booking.created_at)}
                    </p>
                  </div>
                  <div className="sm:text-right">
                    <div className="flex flex-wrap gap-1.5 sm:justify-end">
                      <StatusBadge
                        label={booking.booking_status}
                        tone={booking.booking_status === "CANCELLED" ? "danger" : "indigo"}
                      />
                      <StatusBadge
                        label={`Payment: ${booking.payment_status}`}
                        tone={booking.payment_status === "PAID" ? "success" : "amber"}
                      />
                    </div>
                    <p className="mt-2 text-base font-bold text-[#171717]">
                      {formatCurrency(booking.total_amount)}
                    </p>
                    <p className="text-xs text-zinc-600">
                      Paid: <strong className="text-emerald-700">{formatCurrency(booking.paid_amount)}</strong>
                      {Number(booking.balance_due) > 0 ? (
                        <>
                          {" "}
                          &middot; Due:{" "}
                          <strong className="text-[#E52424]">
                            {formatCurrency(booking.balance_due)}
                          </strong>
                        </>
                      ) : null}
                    </p>
                    {Number(booking.pending_upi_amount) > 0 ? (
                      <p className="text-[11px] font-semibold text-amber-700">
                        Pending UPI Verification: {formatCurrency(booking.pending_upi_amount)}
                      </p>
                    ) : null}
                    {(bookingPaymentsQuery.data ?? []).length > 0 ? (
                      <p className="text-[11px] text-zinc-600">
                        Method:{" "}
                        <strong className="text-[#171717]">
                          {Array.from(
                            new Set(
                              (bookingPaymentsQuery.data ?? []).map((pay) =>
                                pay.payment_method === "UPI_GPAY" ? "UPI / GPay" : "Cash"
                              )
                            )
                          ).join(" + ")}
                        </strong>
                      </p>
                    ) : null}
                    {booking.admin_payment_exception ? (
                      <p className="text-[11px] font-semibold text-amber-800">
                        Admin Payment Exception: {booking.admin_payment_exception_reason}
                      </p>
                    ) : null}
                    <p className="text-xs text-zinc-500">
                      {booking.total_participants} players &middot;{" "}
                      {formatMinutesAsHours(booking.total_allocated_minutes)} total
                    </p>
                  </div>
                </div>

                <div>
                  <h3 className="mb-2 text-sm font-semibold text-[#171717]">
                    Participants ({booking.participants.length})
                  </h3>
                  <div className="overflow-x-auto rounded-xl border border-[#E5E7EB]">
                    <table className="min-w-full divide-y divide-zinc-200 text-left text-xs">
                      <thead className="bg-zinc-50 font-semibold uppercase text-zinc-500">
                        <tr>
                          <th className="px-4 py-2.5">Player</th>
                          <th className="px-4 py-2.5">Allowance</th>
                          <th className="px-4 py-2.5">Share / Paid</th>
                          <th className="px-4 py-2.5">Payment</th>
                          <th className="px-4 py-2.5">Status</th>
                          <th className="px-4 py-2.5 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100">
                        {booking.participants.map((p) => (
                          <tr key={p.id}>
                            <td className="px-4 py-3">
                              <p className="font-semibold text-[#171717]">{p.customer_name}</p>
                              <p className="text-zinc-500">
                                {p.customer_code} &middot; {p.mobile_number}
                              </p>
                            </td>
                            <td className="px-4 py-3 font-medium">
                              <div className="flex items-center gap-2">
                                <span>{formatMinutesAsHours(p.allocated_minutes)}</span>
                                {isModifiable && p.participant_status === "PENDING" ? (
                                  <button
                                    type="button"
                                    disabled={updateDurationMutation.isPending}
                                    onClick={() =>
                                      updateDurationMutation.mutate({
                                        participantId: p.id,
                                        minutes: p.allocated_minutes + 30,
                                      })
                                    }
                                    className="rounded border border-[#E5E7EB] px-1.5 py-0.5 text-[10px] font-semibold text-red-700 hover:bg-red-50"
                                  >
                                    +30m
                                  </button>
                                ) : null}
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <p className="font-semibold text-[#171717]">
                                {formatCurrency(p.unit_price)}
                              </p>
                              <p className="text-[11px] text-zinc-500">
                                Paid {formatCurrency(p.paid_amount)}
                                {Number(p.balance_due) > 0
                                  ? ` · Due ${formatCurrency(p.balance_due)}`
                                  : ""}
                              </p>
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge
                                label={p.payment_status}
                                tone={
                                  p.payment_status === "PAID"
                                    ? "success"
                                    : p.payment_status === "PARTIALLY_PAID"
                                      ? "crimson"
                                      : "amber"
                                }
                              />
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge
                                label={p.participant_status}
                                tone={p.participant_status === "CANCELLED" ? "danger" : "slate"}
                              />
                            </td>
                            <td className="px-4 py-3 text-right">
                              {isModifiable &&
                              p.participant_status === "PENDING" &&
                              booking.participants.length > 1 ? (
                                <button
                                  type="button"
                                  disabled={removeParticipantMutation.isPending}
                                  onClick={() => removeParticipantMutation.mutate(p.id)}
                                  className="rounded p-1 text-rose-600 hover:bg-rose-50"
                                  title="Remove participant before session starts"
                                >
                                  <Trash2 className="h-4 w-4" />
                                </button>
                              ) : (
                                <span className="text-zinc-400">—</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Saved Payment Records */}
                <div>
                  <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-[#171717]">
                    <Receipt className="h-4 w-4 text-[#E52424]" />
                    <span>Payment Records ({(bookingPaymentsQuery.data ?? []).length})</span>
                  </h3>
                  {bookingPaymentsQuery.isLoading ? (
                    <p className="text-xs text-zinc-500">Loading saved payment records...</p>
                  ) : (bookingPaymentsQuery.data ?? []).length === 0 ? (
                    <p className="rounded-xl border border-dashed border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
                      No payment records recorded for this booking yet.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {(bookingPaymentsQuery.data ?? []).map((pay) => (
                        <div
                          key={pay.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E5E7EB] bg-zinc-50 px-4 py-2.5 text-xs"
                        >
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono font-bold text-[#171717]">
                                {pay.receipt_number}
                              </span>
                              <span className="rounded bg-white px-2 py-0.5 font-semibold text-zinc-700 border border-zinc-200">
                                {pay.payment_method === "UPI_GPAY" ? "UPI / GPay" : "Cash"}
                              </span>
                              <StatusBadge
                                label={pay.payment_status}
                                tone={
                                  pay.payment_status === "PAID"
                                    ? "success"
                                    : pay.payment_status === "PENDING"
                                      ? "amber"
                                      : "slate"
                                }
                              />
                            </div>
                            <p className="mt-0.5 text-[11px] text-zinc-500">
                              {formatDateTime(pay.collected_at)}
                              {pay.collected_by_name ? ` · Staff: ${pay.collected_by_name}` : ""}
                              {pay.upi_transaction_ref ? ` · UTR: ${pay.upi_transaction_ref}` : ""}
                            </p>
                          </div>
                          <span className="text-sm font-bold text-[#171717]">
                            {formatCurrency(pay.amount)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {booking.booking_status !== "CANCELLED" && Number(booking.balance_due) > 0 ? (
                  <div className="space-y-3 rounded-xl border border-amber-200 bg-amber-50/60 p-4 text-xs">
                    <div className="flex items-center justify-between">
                      <h4 className="font-bold uppercase text-amber-950">
                        Collect Outstanding Balance ({formatCurrency(booking.balance_due)})
                      </h4>
                    </div>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-4">
                      <Select
                        value={collectParticipantId}
                        onChange={(e) => {
                          setCollectParticipantId(e.target.value);
                          const p = booking.participants.find((item) => item.id === e.target.value);
                          setCollectAmount(
                            p ? String(p.balance_due) : String(booking.balance_due)
                          );
                        }}
                        className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs sm:col-span-2"
                      >
                        <option value="">
                          Full Booking Balance ({formatCurrency(booking.balance_due)})
                        </option>
                        {booking.participants
                          .filter((p) => Number(p.balance_due) > 0)
                          .map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.customer_name} (Due {formatCurrency(p.balance_due)})
                            </option>
                          ))}
                      </Select>
                      <Select
                        value={collectMethod}
                        onChange={(e) =>
                          setCollectMethod(e.target.value as "CASH" | "UPI_GPAY")
                        }
                        className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                      >
                        <option value="CASH">Cash</option>
                        <option value="UPI_GPAY">UPI / GPay</option>
                      </Select>
                      <input
                        type="number"
                        step="0.01"
                        min="1"
                        value={collectAmount || String(booking.balance_due)}
                        onChange={(e) => setCollectAmount(e.target.value)}
                        className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 font-semibold"
                      />
                    </div>
                    {collectMethod === "UPI_GPAY" ? (
                      <div className="space-y-1.5">
                        <input
                          type="text"
                          value={collectUpiRef}
                          onChange={(e) => setCollectUpiRef(e.target.value)}
                          placeholder="UTR / Transaction Reference (Optional)"
                          className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                        <p className="text-[11px] text-zinc-600">
                          Confirm receipt from the customer below to mark this UPI payment PAID immediately (UTR is optional).
                        </p>
                      </div>
                    ) : null}
                    <button
                      type="button"
                      disabled={collectPaymentMutation.isPending}
                      onClick={() => {
                        const targetPart = booking.participants.find(
                          (p) => p.id === collectParticipantId
                        );
                        const amt = Number(
                          collectAmount ||
                            (targetPart ? targetPart.balance_due : booking.balance_due)
                        );
                        collectPaymentMutation.mutate({
                          customer_id: targetPart
                            ? targetPart.customer_id
                            : booking.primary_customer_id,
                          booking_id: booking.id,
                          booking_participant_id: targetPart?.id,
                          amount: amt,
                          payment_method: collectMethod,
                          upi_transaction_ref:
                            collectMethod === "UPI_GPAY" && collectUpiRef.trim()
                              ? collectUpiRef.trim()
                              : undefined,
                          verify_now: true,
                          confirm_upi_received: collectMethod === "UPI_GPAY" ? true : undefined,
                          notes: `Balance payment for ${booking.booking_reference}`,
                        });
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-[#E52424] px-3 py-1.5 font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                    >
                      {collectMethod === "CASH" ? (
                        <Banknote className="h-3.5 w-3.5" />
                      ) : (
                        <Smartphone className="h-3.5 w-3.5" />
                      )}
                      {collectPaymentMutation.isPending
                        ? "Recording..."
                        : collectMethod === "CASH"
                          ? "Record Cash Collection"
                          : "Confirm UPI Payment Received"}
                    </button>
                  </div>
                ) : null}

                {isModifiable ? (
                  <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4">
                    <h4 className="text-xs font-semibold uppercase text-[#525252]">
                      Add Participant to Booking
                    </h4>
                    <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-4">
                      <input
                        type="text"
                        value={addSearch}
                        onChange={(e) => setAddSearch(e.target.value)}
                        placeholder="Filter customer..."
                        className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs"
                      />
                      <Select
                        value={selectedCustomerId}
                        onChange={(e) => setSelectedCustomerId(e.target.value)}
                        className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs sm:col-span-2"
                      >
                        <option value="">Choose player...</option>
                        {addableCustomers.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.full_name} ({c.mobile_number})
                          </option>
                        ))}
                      </Select>
                      <div className="flex gap-2">
                        <input
                          type="number"
                          min="15"
                          step="15"
                          value={addMinutes}
                          onChange={(e) => setAddMinutes(Math.max(15, Number(e.target.value) || 60))}
                          className="w-20 rounded-lg border border-zinc-300 bg-white px-2 py-1.5 text-xs"
                        />
                        <button
                          type="button"
                          disabled={!selectedCustomerId || addParticipantMutation.isPending}
                          onClick={() =>
                            addParticipantMutation.mutate({
                              customer_id: selectedCustomerId,
                              allocated_minutes: addMinutes,
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg bg-[#E52424] px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                        >
                          <Plus className="h-3.5 w-3.5" />
                          Add
                        </button>
                      </div>
                    </div>
                  </div>
                ) : null}
              </>
            ) : null}
          </div>

          <div className="flex items-center justify-between border-t border-[#E5E7EB] px-6 py-4">
            {isModifiable ? (
              <button
                type="button"
                onClick={() => setCancelConfirmOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                <XCircle className="h-4 w-4" />
                Cancel Booking
              </button>
            ) : (
              <div />
            )}
            <button
              type="button"
              onClick={onClose}
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
            >
              Close
            </button>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={cancelConfirmOpen}
        title="Cancel Booking"
        description={`Cancel ${booking?.booking_reference}? Pending participant allowances will be marked cancelled.`}
        confirmLabel="Cancel Booking"
        variant="danger"
        isPending={cancelMutation.isPending}
        onCancel={() => setCancelConfirmOpen(false)}
        onConfirm={() => cancelMutation.mutate()}
      />
    </>
  );
}
