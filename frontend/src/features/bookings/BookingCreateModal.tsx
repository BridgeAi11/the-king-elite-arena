import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Banknote, CheckCircle2, Plus, ShieldAlert, Smartphone, Trash2, UserPlus, Users, X } from "lucide-react";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { facilityService } from "../../services/facilityService";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatCurrency, formatMinutesAsHours } from "../../utils/format";
import { CustomerFormModal } from "../customers/CustomerFormModal";
import type { Booking, BookingType, Customer } from "../../types/facility";
import { Select } from "../../components/ui/Select";

interface ParticipantDraft {
  customer: Customer;
  allocated_minutes: number;
}

interface ParticipantPaymentDraft {
  method: "CASH" | "UPI_GPAY";
  amount: string;
  confirmCash: boolean;
  upiRef: string;
  verifyNow: boolean;
}

type BookingSettlementMode =
  | "COLLECT_SINGLE"
  | "SPLIT_PARTICIPANTS"
  | "MEMBERSHIP"
  | "ADMIN_EXCEPTION";

interface BookingCreateModalProps {
  open: boolean;
  initialType?: BookingType;
  onClose: () => void;
  onCreated: (booking: Booking) => void;
}

export function BookingCreateModal({
  open,
  initialType = "INDIVIDUAL",
  onClose,
  onCreated,
}: BookingCreateModalProps) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [bookingType, setBookingType] = useState<BookingType>(initialType);
  const [sportId, setSportId] = useState("");
  const [bookingDate, setBookingDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [primaryCustomer, setPrimaryCustomer] = useState<Customer | null>(null);
  const [participants, setParticipants] = useState<ParticipantDraft[]>([]);
  const [customerSearch, setCustomerSearch] = useState("");
  const [defaultMinutes, setDefaultMinutes] = useState(120);
  const [notes, setNotes] = useState("");
  const [quickRegisterOpen, setQuickRegisterOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [settlementMode, setSettlementMode] = useState<BookingSettlementMode>("COLLECT_SINGLE");
  const [payMethod, setPayMethod] = useState<"CASH" | "UPI_GPAY">("CASH");
  const [payAmount, setPayAmount] = useState("");
  const [customAmountEdited, setCustomAmountEdited] = useState(false);
  const [confirmCashCollected, setConfirmCashCollected] = useState(false);
  const [upiRef, setUpiRef] = useState("");
  const [confirmUpiReceived, setConfirmUpiReceived] = useState(false);
  const [partPayMap, setPartPayMap] = useState<Record<string, ParticipantPaymentDraft>>({});
  const [exceptionReason, setExceptionReason] = useState("");

  const sportsQuery = useQuery({
    queryKey: ["sports", "active"],
    queryFn: () => facilityService.listSports(true),
    enabled: open,
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "booking-picker", customerSearch],
    queryFn: () =>
      customerService.listCustomers({
        search: customerSearch.trim() || undefined,
        status: "ACTIVE",
      }),
    enabled: open,
  });

  const activeSports = sportsQuery.data ?? [];
  const availableCustomers = customersQuery.data ?? [];

  useEffect(() => {
    if (!open) return;
    setBookingType(initialType);
    setBookingDate(new Date().toISOString().slice(0, 10));
    setPrimaryCustomer(null);
    setParticipants([]);
    setCustomerSearch("");
    setDefaultMinutes(120);
    setNotes("");
    setError(null);
    setSettlementMode("COLLECT_SINGLE");
    setPayMethod("CASH");
    setPayAmount("");
    setCustomAmountEdited(false);
    setConfirmCashCollected(false);
    setUpiRef("");
    setConfirmUpiReceived(false);
    setPartPayMap({});
    setExceptionReason("");
  }, [open, initialType]);

  useEffect(() => {
    if (open && activeSports.length > 0 && !sportId) {
      setSportId(activeSports[0].id);
    }
  }, [open, activeSports, sportId]);

  const selectedSport = useMemo(
    () => activeSports.find((s) => s.id === sportId) ?? null,
    [activeSports, sportId]
  );

  const createMutation = useMutation({
    mutationFn: bookingService.createBooking,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["bookings"] });
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      queryClient.invalidateQueries({ queryKey: ["payment-summary"] });
      queryClient.invalidateQueries({ queryKey: ["revenue-report"] });
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      showToast(
        `Created booking ${created.booking_reference} (${created.payment_status}).`,
        "success"
      );
      onCreated(created);
    },
    onError: (err) => setError(extractApiError(err, "Failed to create booking.")),
  });

  const estimatePrice = (minutes: number) => {
    if (!selectedSport) return 0;
    const rule = selectedSport.active_pricing_rule;
    const rate = Number(
      rule && Number(rule.hourly_rate) > 0 ? rule.hourly_rate : selectedSport.hourly_rate
    );
    const inc = rule ? rule.billing_increment_minutes : selectedSport.billing_increment_minutes;
    const minCharge = Number(rule ? rule.minimum_charge : 0);
    const effectiveMins = Math.max(minutes, selectedSport.min_billable_minutes);
    const billableMins = Math.ceil(effectiveMins / inc) * inc;
    return Number(Math.max((rate * billableMins) / 60, minCharge).toFixed(2));
  };

  const totalMinutes = participants.reduce((acc, p) => acc + p.allocated_minutes, 0);
  const estimatedTotal = Number(
    participants.reduce((acc, p) => acc + estimatePrice(p.allocated_minutes), 0).toFixed(2)
  );

  useEffect(() => {
    if (!open || customAmountEdited) return;
    setPayAmount(estimatedTotal > 0 ? estimatedTotal.toFixed(2) : "");
  }, [open, estimatedTotal, customAmountEdited]);

  const isZeroAmountBooking = participants.length > 0 && estimatedTotal <= 0;

  // Prevent Cash/UPI mode from being active on a zero-value booking
  useEffect(() => {
    if (!open) return;
    if (estimatedTotal <= 0) {
      setConfirmCashCollected(false);
      setConfirmUpiReceived(false);
    }
    if (isZeroAmountBooking && (settlementMode === "COLLECT_SINGLE" || settlementMode === "SPLIT_PARTICIPANTS")) {
      if (user?.role.name === "ADMIN") {
        setSettlementMode("ADMIN_EXCEPTION");
      }
    }
  }, [open, estimatedTotal, isZeroAmountBooking, settlementMode, user?.role.name]);

  if (!open) return null;

  const addCustomerToBooking = (customer: Customer) => {
    setError(null);
    if (bookingType === "INDIVIDUAL") {
      setPrimaryCustomer(customer);
      setParticipants([{ customer, allocated_minutes: defaultMinutes }]);
      return;
    }

    if (!primaryCustomer) {
      setPrimaryCustomer(customer);
    }
    if (participants.some((p) => p.customer.id === customer.id)) {
      setError(`${customer.full_name} is already added to this booking.`);
      return;
    }
    setParticipants((prev) => [...prev, { customer, allocated_minutes: defaultMinutes }]);
  };

  const handleTypeSwitch = (nextType: BookingType) => {
    setBookingType(nextType);
    setError(null);
    if (nextType === "INDIVIDUAL") {
      if (settlementMode === "SPLIT_PARTICIPANTS") {
        setSettlementMode("COLLECT_SINGLE");
      }
      if (participants.length > 1) {
        const kept = participants[0];
        setPrimaryCustomer(kept.customer);
        setParticipants([kept]);
      }
    }
  };

  const parsedPayAmount = Number(payAmount) || 0;
  const isSettledNowPreview =
    estimatedTotal > 0 &&
    parsedPayAmount > 0 &&
    settlementMode === "COLLECT_SINGLE" &&
    (payMethod === "CASH" ? confirmCashCollected : confirmUpiReceived);
  const splitSettledNowPreview =
    estimatedTotal > 0 && settlementMode === "SPLIT_PARTICIPANTS"
      ? participants.reduce((acc, p) => {
          const share = estimatePrice(p.allocated_minutes);
          const draft = partPayMap[p.customer.id];
          const amt = draft ? Number(draft.amount) || 0 : share;
          const ok = draft
            ? draft.method === "CASH"
              ? draft.confirmCash
              : draft.verifyNow
            : false;
          return ok && amt > 0 ? acc + amt : acc;
        }, 0)
      : 0;
  const totalCollectedNowPreview = Number(
    (isSettledNowPreview ? parsedPayAmount : splitSettledNowPreview).toFixed(2)
  );
  const singleBalancePreview = Math.max(0, Number((estimatedTotal - totalCollectedNowPreview).toFixed(2)));
  const resultingPaymentStatus =
    settlementMode === "MEMBERSHIP"
      ? "MEMBERSHIP COVERED"
      : settlementMode === "ADMIN_EXCEPTION"
        ? "ADMIN EXCEPTION (PENDING)"
        : estimatedTotal > 0 && totalCollectedNowPreview >= estimatedTotal
          ? "PAID"
          : totalCollectedNowPreview > 0
            ? "PARTIALLY PAID"
            : "PENDING";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!sportId) {
      setError("Please select a sport.");
      return;
    }
    if (!primaryCustomer) {
      setError("Please select a primary customer.");
      return;
    }
    if (participants.length === 0) {
      setError("Add at least one participant.");
      return;
    }
    if (bookingType === "INDIVIDUAL" && participants.length !== 1) {
      setError("Individual bookings require exactly 1 participant.");
      return;
    }

    if (settlementMode === "COLLECT_SINGLE") {
      if (estimatedTotal <= 0) {
        setError(
          "Zero-value payment confirmation cannot mark a booking as PAID. Free bookings require an authorized Admin Exception with a mandatory reason."
        );
        return;
      }
      if (parsedPayAmount <= 0 || parsedPayAmount > estimatedTotal) {
        setError(`Payment amount must be between ₹1 and ${formatCurrency(estimatedTotal)}.`);
        return;
      }
      if (payMethod === "CASH" && !confirmCashCollected) {
        setError("Confirm Cash received at the counter before confirming the booking.");
        return;
      }
      if (payMethod === "UPI_GPAY" && !confirmUpiReceived) {
        setError("Click 'Confirm UPI Payment Received' after the customer completes UPI/GPay payment.");
        return;
      }
    } else if (settlementMode === "SPLIT_PARTICIPANTS") {
      if (estimatedTotal <= 0) {
        setError(
          "Zero-value split payments cannot mark a booking as PAID. Free bookings require an authorized Admin Exception."
        );
        return;
      }
      for (const p of participants) {
        const share = estimatePrice(p.allocated_minutes);
        if (share <= 0) {
          setError(`Free share for ${p.customer.full_name} cannot be settled as a ₹0 payment.`);
          return;
        }
        const draft = partPayMap[p.customer.id] ?? {
          method: "CASH" as const,
          amount: share.toFixed(2),
          confirmCash: false,
          upiRef: "",
          verifyNow: false,
        };
        const amt = Number(draft.amount) || 0;
        if (amt <= 0 || amt > share) {
          setError(
            `Payment for ${p.customer.full_name} must be between ₹1 and ${formatCurrency(share)}.`
          );
          return;
        }
        if (draft.method === "CASH" && !draft.confirmCash) {
          setError(`Confirm Cash collection for ${p.customer.full_name}.`);
          return;
        }
        if (draft.method === "UPI_GPAY" && !draft.verifyNow) {
          setError(`Confirm UPI Payment Received for ${p.customer.full_name}.`);
          return;
        }
      }
    } else if (settlementMode === "ADMIN_EXCEPTION") {
      if (user?.role.name !== "ADMIN") {
        setError("Only ADMIN users can authorize a booking payment exception.");
        return;
      }
      if (exceptionReason.trim().length < 3) {
        setError("Admin payment exception requires a mandatory reason (minimum 3 characters).");
        return;
      }
    }

    await createMutation.mutateAsync({
      primary_customer_id: primaryCustomer.id,
      sport_id: sportId,
      booking_type: bookingType,
      booking_date: bookingDate,
      notes: notes.trim() || undefined,
      participants: participants.map((p) => ({
        customer_id: p.customer.id,
        allocated_minutes: p.allocated_minutes,
      })),
      ...(settlementMode === "COLLECT_SINGLE"
        ? {
            payment: {
              customer_id: primaryCustomer.id,
              amount: parsedPayAmount,
              payment_method: payMethod,
              confirm_cash_collected: payMethod === "CASH" ? confirmCashCollected : false,
              upi_transaction_ref:
                payMethod === "UPI_GPAY" && upiRef.trim() ? upiRef.trim() : undefined,
              verify_now: payMethod === "UPI_GPAY" ? confirmUpiReceived : false,
              confirm_upi_received: payMethod === "UPI_GPAY" ? confirmUpiReceived : undefined,
            },
          }
        : {}),
      ...(settlementMode === "SPLIT_PARTICIPANTS"
        ? {
            participant_payments: participants.map((p) => {
              const share = estimatePrice(p.allocated_minutes);
              const draft = partPayMap[p.customer.id] ?? {
                method: "CASH" as const,
                amount: share.toFixed(2),
                confirmCash: false,
                upiRef: "",
                verifyNow: false,
              };
              return {
                customer_id: p.customer.id,
                amount: Number(draft.amount),
                payment_method: draft.method,
                confirm_cash_collected: draft.method === "CASH" ? draft.confirmCash : false,
                upi_transaction_ref:
                  draft.method === "UPI_GPAY" && draft.upiRef.trim()
                    ? draft.upiRef.trim()
                    : undefined,
                verify_now: draft.method === "UPI_GPAY" ? draft.verifyNow : false,
                confirm_upi_received: draft.method === "UPI_GPAY" ? draft.verifyNow : undefined,
              };
            }),
          }
        : {}),
      ...(settlementMode === "MEMBERSHIP" ? { covered_by_membership: true } : {}),
      ...(settlementMode === "ADMIN_EXCEPTION"
        ? {
            admin_payment_exception: true,
            admin_payment_exception_reason: exceptionReason.trim(),
          }
        : {}),
    });
  };

  return (
    <>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        role="dialog"
        aria-modal="true"
      >
        <div className="flex max-h-[92vh] w-full max-w-4xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
            <div>
              <h2 className="text-base font-bold text-[#171717]">
                New Shared-Facility Booking
              </h2>
              <p className="text-xs text-zinc-500">
                Shared courts (no court assignment). Timers start independently on player check-in.
              </p>
            </div>
            <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100">
              <X className="h-5 w-5" />
            </button>
          </div>

          <form onSubmit={handleSubmit} className="flex-1 space-y-5 overflow-y-auto p-6">
            {error ? (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
                {error}
              </div>
            ) : null}

            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                  Booking Type
                </label>
                <div className="mt-1.5 grid h-10 grid-cols-2 rounded-lg border border-[#E5E7EB] bg-[#F7F8FA] p-1">
                  <button
                    type="button"
                    onClick={() => handleTypeSwitch("INDIVIDUAL")}
                    className={`rounded-md text-xs font-semibold transition-colors ${
                      bookingType === "INDIVIDUAL"
                        ? "bg-white text-[#E52424] shadow-sm"
                        : "text-[#4B5563] hover:text-[#171717]"
                    }`}
                  >
                    Individual
                  </button>
                  <button
                    type="button"
                    onClick={() => handleTypeSwitch("GROUP")}
                    className={`rounded-md text-xs font-semibold transition-colors ${
                      bookingType === "GROUP"
                        ? "bg-white text-[#E52424] shadow-sm"
                        : "text-[#4B5563] hover:text-[#171717]"
                    }`}
                  >
                    Group
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                  Sport
                </label>
                <Select
                  value={sportId}
                  onChange={(e) => setSportId(e.target.value)}
                  className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm"
                >
                  {activeSports.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} — {formatCurrency(s.active_pricing_rule?.hourly_rate ?? s.hourly_rate)}/hr
                    </option>
                  ))}
                </Select>
                {selectedSport ? (
                  <p className="mt-1 text-[11px] text-[#4B5563]">
                    Min {selectedSport.min_billable_minutes}m &middot;{" "}
                    {selectedSport.active_pricing_rule?.billing_increment_minutes ??
                      selectedSport.billing_increment_minutes}
                    m step
                  </p>
                ) : null}
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                  Booking Date
                </label>
                <input
                  type="date"
                  required
                  value={bookingDate}
                  onChange={(e) => setBookingDate(e.target.value)}
                  className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                  Default Duration (mins)
                </label>
                <input
                  type="number"
                  min="15"
                  step="15"
                  value={defaultMinutes}
                  onChange={(e) => setDefaultMinutes(Math.max(15, Number(e.target.value) || 60))}
                  className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div className="rounded-xl border border-[#E5E7EB] p-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-[#171717]">Select Customers</h3>
                  <button
                    type="button"
                    onClick={() => setQuickRegisterOpen(true)}
                    className="inline-flex items-center gap-1 rounded-lg bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                  >
                    <UserPlus className="h-3.5 w-3.5" />
                    Quick Register
                  </button>
                </div>

                <input
                  type="text"
                  value={customerSearch}
                  onChange={(e) => setCustomerSearch(e.target.value)}
                  placeholder="Search name, phone, or CUST ID..."
                  className="mt-3 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />

                <div className="mt-3 max-h-56 space-y-1.5 overflow-y-auto">
                  {customersQuery.isLoading ? (
                    <p className="text-xs text-zinc-500">Searching customers...</p>
                  ) : availableCustomers.length === 0 ? (
                    <p className="text-xs text-zinc-500">No active customers matched.</p>
                  ) : (
                    availableCustomers.map((c) => {
                      const added = participants.some((p) => p.customer.id === c.id);
                      return (
                        <div
                          key={c.id}
                          className="flex items-center justify-between rounded-xl border border-zinc-100 bg-zinc-50 px-3 py-2 text-xs"
                        >
                          <div>
                            <p className="font-semibold text-[#171717]">{c.full_name}</p>
                            <p className="text-zinc-500">
                              {c.customer_code} &middot; {c.mobile_number}
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={added && bookingType === "GROUP"}
                            onClick={() => addCustomerToBooking(c)}
                            className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-white px-2.5 py-1 font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40"
                          >
                            <Plus className="h-3.5 w-3.5" />
                            {added ? "Selected" : "Add"}
                          </button>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>

              <div className="rounded-xl border border-[#E5E7EB] p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Users className="h-4 w-4 text-[#E52424]" />
                    <h3 className="text-sm font-semibold text-[#171717]">
                      Participants &amp; Independent Allowances ({participants.length})
                    </h3>
                  </div>
                </div>

                {participants.length === 0 ? (
                  <p className="mt-4 rounded-xl border border-dashed border-[#E5E7EB] p-6 text-center text-xs text-zinc-500">
                    Select {bookingType === "INDIVIDUAL" ? "a customer" : "one or more participants"} from
                    the left panel. Each player gets an independent timer on check-in.
                  </p>
                ) : (
                  <div className="mt-3 max-h-60 space-y-2 overflow-y-auto">
                    {participants.map((p, index) => (
                      <div
                        key={p.customer.id}
                        className="flex flex-col gap-2.5 rounded-lg border border-[#E5E7EB] bg-white p-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="truncate font-semibold text-[#171717]">
                              {index + 1}. {p.customer.full_name}
                            </p>
                            {primaryCustomer?.id === p.customer.id ? (
                              <span className="rounded bg-red-50 px-1.5 py-0.5 text-[10px] font-semibold text-[#E52424]">
                                Primary
                              </span>
                            ) : (
                              <button
                                type="button"
                                onClick={() => setPrimaryCustomer(p.customer)}
                                className="text-[10px] font-medium text-[#4B5563] underline hover:text-[#E52424]"
                              >
                                Make Primary
                              </button>
                            )}
                          </div>
                          <p className="mt-0.5 text-[#4B5563]">{p.customer.mobile_number}</p>
                        </div>

                        <div className="flex items-center justify-between gap-2 sm:justify-end">
                          <div className="flex items-center gap-2">
                            <input
                              type="number"
                              min="15"
                              step="15"
                              value={p.allocated_minutes}
                              onChange={(e) => {
                                const mins = Math.max(15, Number(e.target.value) || 15);
                                setParticipants((prev) =>
                                  prev.map((item) =>
                                    item.customer.id === p.customer.id
                                      ? { ...item, allocated_minutes: mins }
                                      : item
                                  )
                                );
                              }}
                              aria-label={`Minutes for ${p.customer.full_name}`}
                              className="h-8 w-20 rounded-lg border border-[#E5E7EB] px-2 text-right text-xs font-semibold text-[#171717]"
                            />
                            <span className="w-12 text-[#4B5563]">
                              {formatMinutesAsHours(p.allocated_minutes)}
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="w-16 text-right font-bold text-[#171717]">
                              {formatCurrency(estimatePrice(p.allocated_minutes))}
                            </span>
                            <button
                              type="button"
                              onClick={() => {
                                const next = participants.filter(
                                  (item) => item.customer.id !== p.customer.id
                                );
                                setParticipants(next);
                                if (primaryCustomer?.id === p.customer.id) {
                                  setPrimaryCustomer(next[0]?.customer ?? null);
                                }
                              }}
                              className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                              title="Remove participant"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="mt-4 rounded-xl bg-zinc-50 p-3 text-xs">
                  <div className="flex justify-between text-[#525252]">
                    <span>Total Player-Hours</span>
                    <span className="font-semibold text-[#171717]">
                      {formatMinutesAsHours(totalMinutes)} ({(totalMinutes / 60).toFixed(2)} hrs)
                    </span>
                  </div>
                  <div className="mt-1 flex justify-between text-sm font-bold text-[#171717]">
                    <span>Estimated Total</span>
                    <span>{formatCurrency(estimatedTotal)}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Payment Summary & Counter Collection Before Confirming Booking */}
            <div className="space-y-4 rounded-xl border border-[#E5E7EB] bg-[#F7F8FA] p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-[#171717]">
                    Booking Payment Summary &amp; Collection
                  </h3>
                  <p className="text-xs text-[#4B5563]">
                    Collect Cash or confirm UPI/GPay payment during booking creation (UTR optional). Booking status stays separate from payment status.
                  </p>
                </div>
                <div className="flex items-center gap-2 text-xs">
                  <span className="rounded-md border border-[#E5E7EB] bg-white px-2 py-1 font-semibold text-[#171717]">
                    Booking: CONFIRMED
                  </span>
                  <span
                    className={`rounded-md px-2 py-1 font-semibold ${
                      resultingPaymentStatus === "PAID"
                        ? "bg-emerald-100 text-emerald-800"
                        : resultingPaymentStatus === "PARTIALLY PAID"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-zinc-200 text-[#171717]"
                    }`}
                  >
                    Payment: {resultingPaymentStatus}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-lg border border-[#E5E7EB] bg-white p-2.5">
                  <span className="block text-[11px] font-medium text-[#4B5563]">Total Player-Hours</span>
                  <strong className="mt-0.5 block text-sm font-bold text-[#171717]">
                    {formatMinutesAsHours(totalMinutes)} ({(totalMinutes / 60).toFixed(2)}h)
                  </strong>
                </div>
                <div className="rounded-lg border border-[#E5E7EB] bg-white p-2.5">
                  <span className="block text-[11px] font-medium text-[#4B5563]">Booking Total</span>
                  <strong className="mt-0.5 block text-sm font-bold text-[#171717]">
                    {formatCurrency(estimatedTotal)}
                  </strong>
                </div>
                <div className="rounded-lg border border-[#E5E7EB] bg-white p-2.5">
                  <span className="block text-[11px] font-medium text-[#4B5563]">Amount Collected</span>
                  <strong className="mt-0.5 block text-sm font-bold text-emerald-700">
                    {formatCurrency(totalCollectedNowPreview)}
                  </strong>
                </div>
                <div className="rounded-lg border border-[#E5E7EB] bg-white p-2.5">
                  <span className="block text-[11px] font-medium text-[#4B5563]">Remaining Balance</span>
                  <strong className={`mt-0.5 block text-sm font-bold ${singleBalancePreview > 0 ? "text-amber-700" : "text-[#171717]"}`}>
                    {formatCurrency(singleBalancePreview)}
                  </strong>
                </div>
              </div>

              {isZeroAmountBooking ? (
                <div className="rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
                  <strong>Free Booking (₹0.00):</strong> Zero-value Cash or UPI confirmations cannot mark a booking as PAID.
                  {user?.role.name === "ADMIN"
                    ? " Use Admin Exception below with a mandatory audit reason, or Active Membership if applicable."
                    : " An authorized Admin Exception is required for free bookings."}
                </div>
              ) : null}

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={isZeroAmountBooking}
                  onClick={() => setSettlementMode("COLLECT_SINGLE")}
                  className={`h-9 rounded-lg border px-3 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-45 ${
                    settlementMode === "COLLECT_SINGLE"
                      ? "border-[#E52424] bg-white text-[#E52424] shadow-sm"
                      : "border-[#E5E7EB] bg-white text-[#4B5563] hover:text-[#171717]"
                  }`}
                >
                  Collect Payment ({bookingType === "GROUP" ? "Combined" : "Cash / UPI"})
                </button>
                {bookingType === "GROUP" && participants.length > 1 ? (
                  <button
                    type="button"
                    disabled={isZeroAmountBooking}
                    onClick={() => setSettlementMode("SPLIT_PARTICIPANTS")}
                    className={`h-9 rounded-lg border px-3 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-45 ${
                      settlementMode === "SPLIT_PARTICIPANTS"
                        ? "border-[#E52424] bg-white text-[#E52424] shadow-sm"
                        : "border-[#E5E7EB] bg-white text-[#4B5563] hover:text-[#171717]"
                    }`}
                  >
                    Split Per Participant
                  </button>
                ) : null}
                <button
                  type="button"
                  onClick={() => setSettlementMode("MEMBERSHIP")}
                  className={`h-9 rounded-lg border px-3 text-xs font-semibold transition ${
                    settlementMode === "MEMBERSHIP"
                      ? "border-emerald-600 bg-white text-emerald-700 shadow-sm"
                      : "border-[#E5E7EB] bg-white text-[#4B5563] hover:text-[#171717]"
                  }`}
                >
                  Active Membership
                </button>
                {user?.role.name === "ADMIN" ? (
                  <button
                    type="button"
                    onClick={() => setSettlementMode("ADMIN_EXCEPTION")}
                    className={`h-9 rounded-lg border px-3 text-xs font-semibold transition ${
                      settlementMode === "ADMIN_EXCEPTION"
                        ? "border-amber-600 bg-white text-amber-800 shadow-sm"
                        : "border-[#E5E7EB] bg-white text-[#4B5563] hover:text-[#171717]"
                    }`}
                  >
                    Admin Exception
                  </button>
                ) : null}
              </div>

              {settlementMode === "COLLECT_SINGLE" ? (
                <div className="space-y-3 rounded-xl border border-[#E5E7EB] bg-white p-4">
                  {participants.length === 0 ? (
                    <p className="text-xs text-[#4B5563]">
                      Add at least one customer participant above to calculate the booking total and record payment.
                    </p>
                  ) : isZeroAmountBooking ? (
                    <p className="text-xs font-medium text-amber-800">
                      Counter Cash/UPI collection is disabled for ₹0.00 bookings. Select Active Membership or request an Admin Exception.
                    </p>
                  ) : (
                    <>
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        <div>
                          <label className="block text-xs font-semibold uppercase text-[#4B5563]">
                            Payment Method
                          </label>
                          <div className="mt-1.5 grid grid-cols-2 gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setPayMethod("CASH");
                                setConfirmUpiReceived(false);
                              }}
                              className={`inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border text-xs font-semibold ${
                                payMethod === "CASH"
                                  ? "border-[#E52424] bg-red-50 text-[#E52424]"
                                  : "border-[#E5E7EB] text-[#4B5563]"
                              }`}
                            >
                              <Banknote className="h-3.5 w-3.5" />
                              Cash
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setPayMethod("UPI_GPAY");
                                setConfirmCashCollected(false);
                              }}
                              className={`inline-flex h-10 items-center justify-center gap-1.5 rounded-lg border text-xs font-semibold ${
                                payMethod === "UPI_GPAY"
                                  ? "border-[#E52424] bg-red-50 text-[#E52424]"
                                  : "border-[#E5E7EB] text-[#4B5563]"
                              }`}
                            >
                              <Smartphone className="h-3.5 w-3.5" />
                              UPI / GPay
                            </button>
                          </div>
                        </div>

                        <div>
                          <label className="block text-xs font-semibold uppercase text-[#4B5563]">
                            Amount to Collect (Supports Partial)
                          </label>
                          <input
                            type="number"
                            step="0.01"
                            min="1"
                            max={estimatedTotal || undefined}
                            value={payAmount}
                            onChange={(e) => {
                              setCustomAmountEdited(true);
                              setPayAmount(e.target.value);
                            }}
                            className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] px-3 text-sm font-semibold text-[#171717] focus:border-[#E52424] focus:outline-none"
                          />
                        </div>
                      </div>

                      {payMethod === "CASH" ? (
                        parsedPayAmount > 0 ? (
                          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2.5 text-xs font-semibold text-emerald-900">
                            <input
                              type="checkbox"
                              checked={confirmCashCollected}
                              onChange={(e) => setConfirmCashCollected(e.target.checked)}
                              className="h-4 w-4 rounded border-emerald-300 text-emerald-600"
                            />
                            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                            <span>
                              I confirm Cash of {formatCurrency(parsedPayAmount)} has been collected at the counter (marks booking{" "}
                              {singleBalancePreview === 0 ? "PAID" : "PARTIALLY PAID"}).
                            </span>
                          </label>
                        ) : (
                          <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                            Enter a positive Cash amount greater than ₹0.00 to record settlement.
                          </p>
                        )
                      ) : (
                        <div className="space-y-2.5 rounded-lg border border-emerald-200 bg-emerald-50/50 p-3 text-xs">
                          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 sm:items-center">
                            <input
                              type="text"
                              value={upiRef}
                              onChange={(e) => setUpiRef(e.target.value)}
                              placeholder="UTR / Transaction Ref (Optional)"
                              className="h-9 rounded-lg border border-[#E5E7EB] bg-white px-3 text-xs"
                            />
                            <button
                              type="button"
                              disabled={parsedPayAmount <= 0}
                              onClick={() => setConfirmUpiReceived((prev) => !prev)}
                              className={`inline-flex h-9 items-center justify-center gap-2 rounded-lg border px-3 text-xs font-semibold transition-colors disabled:opacity-45 ${
                                confirmUpiReceived
                                  ? "border-emerald-600 bg-emerald-600 text-white shadow-sm"
                                  : "border-[#E5E7EB] bg-white text-[#171717] hover:bg-zinc-50"
                              }`}
                            >
                              <CheckCircle2 className="h-4 w-4" />
                              {confirmUpiReceived
                                ? "UPI Payment Confirmed (PAID)"
                                : "Confirm UPI Payment Received"}
                            </button>
                          </div>
                          <p className="text-[11px] text-[#4B5563]">
                            UTR is optional. Click &ldquo;Confirm UPI Payment Received&rdquo; after confirming receipt from the customer to mark the booking{" "}
                            {singleBalancePreview === 0 ? "PAID" : "PARTIALLY PAID"} immediately.
                          </p>
                        </div>
                      )}
                    </>
                  )}
                </div>
              ) : null}

              {settlementMode === "SPLIT_PARTICIPANTS" ? (
                <div className="space-y-2">
                  {participants.map((p) => {
                    const share = estimatePrice(p.allocated_minutes);
                    const draft = partPayMap[p.customer.id] ?? {
                      method: "CASH" as const,
                      amount: share.toFixed(2),
                      confirmCash: false,
                      upiRef: "",
                      verifyNow: false,
                    };
                    const setDraft = (patch: Partial<ParticipantPaymentDraft>) =>
                      setPartPayMap((prev) => ({
                        ...prev,
                        [p.customer.id]: { ...draft, ...patch },
                      }));
                    return (
                      <div
                        key={p.customer.id}
                        className="space-y-2 rounded-xl border border-[#E5E7EB] bg-white p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-[#171717]">
                            {p.customer.full_name} ({formatMinutesAsHours(p.allocated_minutes)} &middot; Share{" "}
                            {formatCurrency(share)})
                          </span>
                          <div className="flex items-center gap-2">
                            <Select
                              value={draft.method}
                              onChange={(e) =>
                                setDraft({ method: e.target.value as "CASH" | "UPI_GPAY" })
                              }
                              className="rounded-lg border border-zinc-300 bg-white px-2 py-1 text-xs"
                            >
                              <option value="CASH">Cash</option>
                              <option value="UPI_GPAY">UPI / GPay</option>
                            </Select>
                            <input
                              type="number"
                              step="0.01"
                              min="1"
                              max={share}
                              value={draft.amount}
                              onChange={(e) => setDraft({ amount: e.target.value })}
                              className="w-24 rounded-lg border border-zinc-300 px-2 py-1 text-right font-semibold"
                            />
                          </div>
                        </div>
                        {draft.method === "CASH" ? (
                          <label className="inline-flex cursor-pointer items-center gap-2 text-emerald-800">
                            <input
                              type="checkbox"
                              checked={draft.confirmCash}
                              onChange={(e) => setDraft({ confirmCash: e.target.checked })}
                            />
                            Confirm Cash ({formatCurrency(Number(draft.amount) || 0)}) collected
                          </label>
                        ) : (
                          <div className="flex flex-wrap items-center gap-2">
                            <input
                              type="text"
                              value={draft.upiRef}
                              onChange={(e) => setDraft({ upiRef: e.target.value })}
                              placeholder="UTR / Transaction Ref (Optional)"
                              className="flex-1 rounded-lg border border-zinc-300 px-2.5 py-1.5 text-xs"
                            />
                            <button
                              type="button"
                              onClick={() => setDraft({ verifyNow: !draft.verifyNow })}
                              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold ${
                                draft.verifyNow
                                  ? "border-emerald-600 bg-emerald-600 text-white"
                                  : "border-zinc-300 bg-white text-[#171717] hover:bg-zinc-50"
                              }`}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              {draft.verifyNow ? "UPI Confirmed (PAID)" : "Confirm UPI Payment Received"}
                            </button>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : null}

              {settlementMode === "MEMBERSHIP" ? (
                <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900">
                  Booking will rely on each participant&apos;s own active paid {selectedSport?.name ?? "sport"} membership balance (deducted independently on check-out; group balances are never shared).
                </p>
              ) : null}

              {settlementMode === "ADMIN_EXCEPTION" ? (
                <div className="space-y-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs">
                  <div className="flex items-center gap-2 font-bold text-amber-900">
                    <ShieldAlert className="h-4 w-4 text-amber-700" />
                    <span>Authorized Admin Payment Exception (Audit Logged)</span>
                  </div>
                  <input
                    type="text"
                    value={exceptionReason}
                    onChange={(e) => setExceptionReason(e.target.value)}
                    placeholder="Mandatory Admin reason for confirming without immediate payment..."
                    className="w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
              ) : null}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-zinc-500">Notes (Optional)</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Group instructions, flexible arrival notes..."
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
              />
            </div>

            <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
              <button
                type="button"
                onClick={onClose}
                className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-5 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                {createMutation.isPending ? "Creating Booking..." : "Confirm Booking"}
              </button>
            </div>
          </form>
        </div>
      </div>

      <CustomerFormModal
        open={quickRegisterOpen}
        editingCustomer={null}
        onClose={() => setQuickRegisterOpen(false)}
        onSaved={(customer, reused) => {
          queryClient.invalidateQueries({ queryKey: ["customers"] });
          showToast(
            reused
              ? `Reused existing profile for ${customer.full_name}.`
              : `Registered ${customer.full_name}.`,
           "success"
          );
          setQuickRegisterOpen(false);
          addCustomerToBooking(customer);
        }}
      />
    </>
  );
}
