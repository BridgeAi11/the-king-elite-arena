import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Banknote,
  CheckCircle2,
  Clock,
  CreditCard,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Smartphone,
  X,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import { billingService } from "../../services/billingService";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { extractApiError, formatCurrency, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { PaymentMethod, PaymentRecord } from "../../types/billing";
import { Select } from "../../components/ui/Select";

const STATUS_TONE: Record<string, "success" | "amber" | "danger" | "crimson" | "obsidian" | "slate"> = {
  PAID: "success",
  PENDING: "amber",
  PARTIALLY_PAID: "crimson",
  FAILED: "danger",
  REFUNDED: "slate",
  CANCELLED: "slate",
};

const PAGE_SIZE = 15;

export function PaymentsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const isAdmin = user?.role.name === "ADMIN";

  const [activeTab, setActiveTab] = useState<"management" | "history">("management");
  const [search, setSearch] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(0);

  // Collect payment modal state
  const [collectOpen, setCollectOpen] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [targetType, setTargetType] = useState<"GENERAL" | "BOOKING" | "MEMBERSHIP" | "INVOICE">("GENERAL");
  const [targetId, setTargetId] = useState("");
  const [amount, setAmount] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>("CASH");
  const [upiRef, setUpiRef] = useState("");
  const [verifyNow, setVerifyNow] = useState(true);
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [notes, setNotes] = useState("");
  const [collectError, setCollectError] = useState<string | null>(null);

  // Verify UPI modal state
  const [verifyTarget, setVerifyTarget] = useState<PaymentRecord | null>(null);
  const [verifyUpiRef, setVerifyUpiRef] = useState("");
  const [verifyNotes, setVerifyNotes] = useState("");

  // Refund modal state (Admin only)
  const [refundTarget, setRefundTarget] = useState<PaymentRecord | null>(null);
  const [refundAmount, setRefundAmount] = useState("");
  const [refundReason, setRefundReason] = useState("");

  useEffect(() => {
    setPage(0);
  }, [search, methodFilter, statusFilter, dateFrom, dateTo, activeTab]);

  const effectiveStatusFilter =
    activeTab === "management" ? statusFilter : statusFilter;

  const paymentsQuery = useQuery({
    queryKey: [
     "payments",
      activeTab,
      search,
      methodFilter,
      effectiveStatusFilter,
      dateFrom,
      dateTo,
      page,
    ],
    queryFn: () =>
      billingService.listPayments({
        search: search.trim() || undefined,
        payment_method: methodFilter || undefined,
        payment_status: effectiveStatusFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  });

  const summaryQuery = useQuery({
    queryKey: ["payment-summary", dateFrom, dateTo, methodFilter, effectiveStatusFilter],
    queryFn: () =>
      billingService.getPaymentSummary({
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        payment_method: methodFilter || undefined,
        payment_status: effectiveStatusFilter || undefined,
      }),
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "payments-modal"],
    queryFn: () => customerService.listCustomers({ status: "ACTIVE" }),
    enabled: collectOpen,
  });

  const customerBookingsQuery = useQuery({
    queryKey: ["bookings", "payment-target", customerId],
    queryFn: async () => {
      const all = await bookingService.listBookings();
      return all.filter(
        (b) =>
          b.primary_customer.id === customerId ||
          b.participants.some((p) => p.customer_id === customerId)
      );
    },
    enabled: collectOpen && Boolean(customerId) && targetType === "BOOKING",
  });

  const customerMembershipsQuery = useQuery({
    queryKey: ["memberships", "payment-target", customerId],
    queryFn: () => billingService.listMemberships({ customer_id: customerId }),
    enabled: collectOpen && Boolean(customerId) && targetType === "MEMBERSHIP",
  });

  const customerInvoicesQuery = useQuery({
    queryKey: ["invoices", "payment-target", customerId],
    queryFn: () => billingService.listInvoices({ customer_id: customerId }),
    enabled: collectOpen && Boolean(customerId) && targetType === "INVOICE",
  });

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["payments"] });
    queryClient.invalidateQueries({ queryKey: ["payment-summary"] });
    queryClient.invalidateQueries({ queryKey: ["memberships"] });
    queryClient.invalidateQueries({ queryKey: ["bookings"] });
    queryClient.invalidateQueries({ queryKey: ["invoices"] });
    queryClient.invalidateQueries({ queryKey: ["revenue-report"] });
    queryClient.invalidateQueries({ queryKey: ["membership-summary"] });
  };

  const openCollectModal = () => {
    setCustomerId("");
    setTargetType("GENERAL");
    setTargetId("");
    setAmount("");
    setPaymentMethod("CASH");
    setUpiRef("");
    setVerifyNow(true);
    setIdempotencyKey(`PAY-${Date.now()}-${Math.random().toString(36).slice(2, 7).toUpperCase()}`);
    setNotes("");
    setCollectError(null);
    setCollectOpen(true);
  };

  const collectMutation = useMutation({
    mutationFn: billingService.createPayment,
    onSuccess: (payment) => {
      refreshAll();
      showToast(
        `Receipt ${payment.receipt_number} recorded (${payment.payment_status}).`,
       "success"
      );
      setCollectOpen(false);
    },
    onError: (err) => setCollectError(extractApiError(err, "Failed to record payment.")),
  });

  const verifyMutation = useMutation({
    mutationFn: ({
      paymentId,
      upi_transaction_ref,
      notes: verifyNoteText,
    }: {
      paymentId: string;
      upi_transaction_ref?: string;
      notes?: string;
    }) => billingService.verifyPayment(paymentId, { upi_transaction_ref, notes: verifyNoteText }),
    onSuccess: (payment) => {
      refreshAll();
      showToast(`UPI payment ${payment.receipt_number} confirmed and marked PAID.`, "success");
      setVerifyTarget(null);
    },
    onError: (err) => showToast(extractApiError(err, "UPI confirmation failed."), "error"),
  });

  const refundMutation = useMutation({
    mutationFn: ({
      paymentId,
      refund_amount,
      reason,
    }: {
      paymentId: string;
      refund_amount?: number;
      reason: string;
    }) => billingService.refundPayment(paymentId, { refund_amount, reason }),
    onSuccess: (payment) => {
      refreshAll();
      showToast(`Refund issued for receipt ${payment.receipt_number}.`, "success");
      setRefundTarget(null);
    },
    onError: (err) => showToast(extractApiError(err, "Refund failed."), "error"),
  });

  const handleCollectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCollectError(null);

    const parsedAmount = Number(amount);
    if (!customerId) {
      setCollectError("Please select a customer.");
      return;
    }
    if (!parsedAmount || parsedAmount <= 0) {
      setCollectError("Enter a valid positive amount.");
      return;
    }
    if (paymentMethod === "UPI_GPAY" && !verifyNow) {
      setCollectError("Confirm UPI Payment Received before recording payment as PAID.");
      return;
    }

    await collectMutation.mutateAsync({
      customer_id: customerId,
      booking_id: targetType === "BOOKING" && targetId ? targetId : undefined,
      customer_membership_id: targetType === "MEMBERSHIP" && targetId ? targetId : undefined,
      invoice_id: targetType === "INVOICE" && targetId ? targetId : undefined,
      amount: parsedAmount,
      payment_method: paymentMethod,
      upi_transaction_ref: paymentMethod === "UPI_GPAY" ? upiRef.trim() || undefined : undefined,
      verify_now: paymentMethod === "UPI_GPAY" ? verifyNow : true,
      confirm_upi_received: paymentMethod === "UPI_GPAY" ? verifyNow : undefined,
      idempotency_key: idempotencyKey.trim() || undefined,
      notes: notes.trim() || undefined,
    });
  };

  const payments = paymentsQuery.data ?? [];
  const summary = summaryQuery.data;

  const displayedPayments =
    activeTab === "management"
      ? payments.filter((p) => p.payment_status === "PENDING" || p.payment_status === "PARTIALLY_PAID" || statusFilter !== "")
      : payments;

  return (
    <div className="space-y-6 min-w-0">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div className="min-w-0">
          <h2 className="text-xl font-bold text-[#171717]">Counter Payments &amp; History</h2>
          <p className="text-sm text-[#525252]">
            Collect Cash and verified UPI / GPay payments, verify pending UPI transfers, and audit
            refunds.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 shrink-0">
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <button
            type="button"
            onClick={openCollectModal}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <Plus className="h-4 w-4" />
            Collect Payment
          </button>
        </div>
      </div>

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-zinc-500">
              Today&apos;s Collection
            </span>
            <Banknote className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#171717]">
            {formatCurrency(summary?.todays_collection ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            Cash: {formatCurrency(summary?.today_cash ?? 0)} &middot; UPI:{" "}
            {formatCurrency(summary?.today_upi ?? 0)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-zinc-500">Verified Paid</span>
            <CheckCircle2 className="h-4 w-4 text-[#E52424]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#171717]">
            {formatCurrency(summary?.total_paid_amount ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-500">{summary?.paid_count ?? 0} settled receipts</p>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-amber-800">
              Pending Verification
            </span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-950">
            {formatCurrency(summary?.total_pending_amount ?? 0)}
          </p>
          <p className="mt-1 text-xs text-amber-800">
            {summary?.pending_count ?? 0} awaiting UPI / counter settlement
          </p>
        </div>

        <div className="rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-zinc-500">Refunded Total</span>
            <RotateCcw className="h-4 w-4 text-zinc-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#171717]">
            {formatCurrency(summary?.total_refunded_amount ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            {summary?.refunded_count ?? 0} refunded transactions
          </p>
        </div>
      </div>

      {/* Responsive Scrollable Tabs */}
      <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
        <button
          type="button"
          onClick={() => setActiveTab("management")}
          className={`shrink-0 whitespace-nowrap rounded-xl px-4 py-2 text-xs font-semibold transition-colors sm:text-sm ${
            activeTab === "management"
              ? "bg-[#E52424] text-white shadow-sm"
              : "border border-[#E5E7EB] bg-white text-[#525252] hover:bg-zinc-100 hover:text-[#171717]"
          }`}
        >
          Counter Queue &amp; Verifications
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("history")}
          className={`shrink-0 whitespace-nowrap rounded-xl px-4 py-2 text-xs font-semibold transition-colors sm:text-sm ${
            activeTab === "history"
              ? "bg-[#E52424] text-white shadow-sm"
              : "border border-[#E5E7EB] bg-white text-[#525252] hover:bg-zinc-100 hover:text-[#171717]"
          }`}
        >
          Full Payment History
        </button>
      </div>

      {/* Responsive Filters (Zero 360px overflow) */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-card sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative min-w-0 sm:col-span-2 lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Receipt, UPI ref, customer name or mobile..."
            className="w-full min-w-0 rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm focus:border-red-600 focus:outline-none focus:ring-2 focus:ring-red-600/15"
          />
        </div>
        <Select
          value={methodFilter}
          onChange={(e) => setMethodFilter(e.target.value)}
          aria-label="Filter by payment method"
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-red-600 focus:outline-none"
        >
          <option value="">All Methods</option>
          <option value="CASH">CASH</option>
          <option value="UPI_GPAY">UPI / GPay</option>
        </Select>
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by payment status"
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-red-600 focus:outline-none"
        >
          <option value="">{activeTab === "management" ? "Pending & Partial" : "All Statuses"}</option>
          <option value="PAID">PAID</option>
          <option value="PENDING">PENDING</option>
          <option value="PARTIALLY_PAID">PARTIALLY_PAID</option>
          <option value="FAILED">FAILED</option>
          <option value="REFUNDED">REFUNDED</option>
          <option value="CANCELLED">CANCELLED</option>
        </Select>
        <div className="grid grid-cols-2 gap-2 min-w-0 sm:col-span-2 lg:col-span-1">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            aria-label="Date From"
            className="w-full min-w-0 rounded-xl border border-zinc-300 px-2 py-2 text-xs"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            aria-label="Date To"
            className="w-full min-w-0 rounded-xl border border-zinc-300 px-2 py-2 text-xs"
          />
        </div>
      </div>

      {/* Responsive Mobile Cards + Desktop Table */}
      <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-card">
        {paymentsQuery.isLoading ? (
          <div className="p-8 text-center text-sm text-zinc-500">Loading payment records...</div>
        ) : paymentsQuery.isError ? (
          <div className="p-8 text-center text-sm text-[#E52424]">
            {extractApiError(paymentsQuery.error, "Failed to load payments.")}
          </div>
        ) : displayedPayments.length === 0 ? (
          <div className="p-10 text-center text-sm text-zinc-500">
            {activeTab === "management" && !statusFilter
              ? "No pending UPI verifications or unpaid counter records."
              : "No payment records matched your filters."}
          </div>
        ) : (
          <>
            {/* Mobile Card List */}
            <div className="divide-y divide-zinc-200 md:hidden">
              {displayedPayments.map((payment) => (
                <div key={payment.id} className="space-y-3 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-bold text-[#171717]">
                        {payment.receipt_number}
                      </p>
                      <p className="text-xs text-zinc-500">{formatDateTime(payment.collected_at)}</p>
                    </div>
                    <StatusBadge
                      label={payment.payment_status}
                      tone={STATUS_TONE[payment.payment_status] ?? "slate"}
                    />
                  </div>

                  <div className="flex items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-[#171717]">{payment.customer_name}</p>
                      <p className="truncate text-xs text-zinc-500">
                        {payment.customer_code} &middot; {payment.mobile_number}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-base font-bold text-[#171717]">
                        {formatCurrency(payment.amount)}
                      </p>
                      {Number(payment.refund_amount) > 0 ? (
                        <p className="text-[11px] text-[#E52424]">
                          Refunded: {formatCurrency(payment.refund_amount)}
                        </p>
                      ) : null}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-zinc-50 px-3 py-2 text-xs text-[#525252]">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-800">
                      {payment.payment_method === "CASH" ? (
                        <Banknote className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Smartphone className="h-3.5 w-3.5 text-[#E52424]" />
                      )}
                      {payment.payment_method}
                    </span>
                    <span className="truncate font-mono text-[11px]">
                      {payment.booking_reference
                        ? `Booking: ${payment.booking_reference}`
                        : payment.session_code
                        ? `Session: ${payment.session_code}`
                        : payment.invoice_number
                        ? `Invoice: ${payment.invoice_number}`
                        : payment.customer_membership_id
                        ? "Membership Wallet"
                        : "Counter Charge"}
                    </span>
                  </div>

                  {(payment.payment_method === "UPI_GPAY" && payment.payment_status === "PENDING") ||
                  (isAdmin && payment.payment_status === "PAID") ? (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {payment.payment_method === "UPI_GPAY" &&
                      payment.payment_status === "PENDING" ? (
                        <button
                          type="button"
                          onClick={() => {
                            setVerifyTarget(payment);
                            setVerifyUpiRef(payment.upi_transaction_ref ?? "");
                            setVerifyNotes("");
                          }}
                          className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                        >
                          Verify UPI
                        </button>
                      ) : null}
                      {isAdmin && payment.payment_status === "PAID" ? (
                        <button
                          type="button"
                          onClick={() => {
                            setRefundTarget(payment);
                            setRefundAmount(payment.amount);
                            setRefundReason("");
                          }}
                          className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100"
                        >
                          Refund
                        </button>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>

            {/* Desktop Table */}
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
                <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                  <tr>
                    <th className="px-4 py-3">Receipt &amp; Time</th>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Linked Reference</th>
                    <th className="px-4 py-3">Method &amp; UPI Ref</th>
                    <th className="px-4 py-3">Amount</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100">
                  {displayedPayments.map((payment) => (
                    <tr key={payment.id} className="hover:bg-zinc-50/70">
                      <td className="px-4 py-3">
                        <p className="font-mono text-xs font-bold text-[#171717]">
                          {payment.receipt_number}
                        </p>
                        <p className="text-xs text-zinc-500">
                          {formatDateTime(payment.collected_at)}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#171717]">{payment.customer_name}</p>
                        <p className="text-xs text-zinc-500">
                          {payment.customer_code} &middot; {payment.mobile_number}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-xs text-[#525252]">
                        {payment.booking_reference ? (
                          <span className="block font-medium">
                            Booking: {payment.booking_reference}
                          </span>
                        ) : null}
                        {payment.session_code ? (
                          <span className="block font-medium">Session: {payment.session_code}</span>
                        ) : null}
                        {payment.invoice_number ? (
                          <span className="block font-medium">
                            Invoice: {payment.invoice_number}
                          </span>
                        ) : null}
                        {payment.customer_membership_id ? (
                          <span className="block font-medium text-red-700">Membership Wallet</span>
                        ) : null}
                        {!payment.booking_reference &&
                        !payment.session_code &&
                        !payment.invoice_number &&
                        !payment.customer_membership_id ? (
                          <span className="text-zinc-400">Counter Charge</span>
                        ) : null}
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-800">
                          {payment.payment_method === "CASH" ? (
                            <Banknote className="h-3.5 w-3.5 text-emerald-600" />
                          ) : (
                            <Smartphone className="h-3.5 w-3.5 text-[#E52424]" />
                          )}
                          {payment.payment_method}
                        </span>
                        {payment.upi_transaction_ref ? (
                          <p className="font-mono text-[11px] text-zinc-500">
                            Ref: {payment.upi_transaction_ref}
                          </p>
                        ) : null}
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-bold text-[#171717]">{formatCurrency(payment.amount)}</p>
                        {Number(payment.refund_amount) > 0 ? (
                          <p className="text-[11px] text-[#E52424]">
                            Refunded: {formatCurrency(payment.refund_amount)}
                          </p>
                        ) : null}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge
                          label={payment.payment_status}
                          tone={STATUS_TONE[payment.payment_status] ?? "slate"}
                        />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="flex justify-end gap-2">
                          {payment.payment_method === "UPI_GPAY" &&
                          payment.payment_status === "PENDING" ? (
                            <button
                              type="button"
                              onClick={() => {
                                setVerifyTarget(payment);
                                setVerifyUpiRef(payment.upi_transaction_ref ?? "");
                                setVerifyNotes("");
                              }}
                              className="rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
                            >
                              Verify UPI
                            </button>
                          ) : null}
                          {isAdmin && payment.payment_status === "PAID" ? (
                            <button
                              type="button"
                              onClick={() => {
                                setRefundTarget(payment);
                                setRefundAmount(payment.amount);
                                setRefundReason("");
                              }}
                              className="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                            >
                              Refund
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {/* Responsive Pagination */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
          <span>
            Showing page {page + 1} ({displayedPayments.length} items)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              className="rounded-lg border border-zinc-300 px-3 py-1 font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={payments.length < PAGE_SIZE}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-zinc-300 px-3 py-1 font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Collect Payment Modal */}
      {collectOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="flex max-h-[90vh] w-full max-w-xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
              <div className="flex items-center gap-2">
                <CreditCard className="h-5 w-5 text-[#E52424]" />
                <div>
                  <h3 className="text-base font-bold text-[#171717]">Collect Counter Payment</h3>
                  <p className="text-xs text-zinc-500">
                    Protected by idempotency key against duplicate submissions
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setCollectOpen(false)}
                className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCollectSubmit} className="flex-1 space-y-4 overflow-y-auto p-6">
              {collectError ? (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  <span>{collectError}</span>
                </div>
              ) : null}

              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Customer *
                </label>
                <Select
                  required
                  value={customerId}
                  onChange={(e) => {
                    setCustomerId(e.target.value);
                    setTargetId("");
                  }}
                  className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select customer...</option>
                  {(customersQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.customer_code} &middot; {c.mobile_number})
                    </option>
                  ))}
                </Select>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Apply Payment To
                  </label>
                  <Select
                    value={targetType}
                    onChange={(e) => {
                      setTargetType(
                        e.target.value as "GENERAL" | "BOOKING" | "MEMBERSHIP" | "INVOICE"
                      );
                      setTargetId("");
                    }}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="GENERAL">Direct Counter Charge</option>
                    <option value="BOOKING">Customer Booking</option>
                    <option value="MEMBERSHIP">Pending Membership</option>
                    <option value="INVOICE">Open Invoice</option>
                  </Select>
                </div>

                {targetType !== "GENERAL" ? (
                  <div>
                    <label className="block text-xs font-semibold uppercase text-zinc-500">
                      Select {targetType}
                    </label>
                    <Select
                      value={targetId}
                      onChange={(e) => {
                        setTargetId(e.target.value);
                        if (targetType === "BOOKING") {
                          const bk = (customerBookingsQuery.data ?? []).find(
                            (b) => b.id === e.target.value
                          );
                          if (bk) setAmount(String(bk.total_amount));
                        } else if (targetType === "MEMBERSHIP") {
                          const ms = (customerMembershipsQuery.data ?? []).find(
                            (m) => m.id === e.target.value
                          );
                          if (ms) setAmount(String(ms.plan_price));
                        } else if (targetType === "INVOICE") {
                          const inv = (customerInvoicesQuery.data ?? []).find(
                            (i) => i.id === e.target.value
                          );
                          if (inv) setAmount(String(inv.balance_due));
                        }
                      }}
                      className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                    >
                      <option value="">Choose record...</option>
                      {targetType === "BOOKING"
                        ? (customerBookingsQuery.data ?? []).map((b) => (
                            <option key={b.id} value={b.id}>
                              {b.booking_reference} ({formatCurrency(b.total_amount)} -{" "}
                              {b.payment_status})
                            </option>
                          ))
                        : null}
                      {targetType === "MEMBERSHIP"
                        ? (customerMembershipsQuery.data ?? []).map((m) => (
                            <option key={m.id} value={m.id}>
                              {m.plan_name} ({formatCurrency(m.plan_price)} - {m.status})
                            </option>
                          ))
                        : null}
                      {targetType === "INVOICE"
                        ? (customerInvoicesQuery.data ?? []).map((inv) => (
                            <option key={inv.id} value={inv.id}>
                              {inv.invoice_number} (Due: {formatCurrency(inv.balance_due)})
                            </option>
                          ))
                        : null}
                    </Select>
                  </div>
                ) : null}
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Amount (INR) *
                  </label>
                  <input
                    type="number"
                    min="0.01"
                    step="0.01"
                    required
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    placeholder="0.00"
                    className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm font-semibold"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Payment Method *
                  </label>
                  <Select
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value as PaymentMethod)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="CASH">Cash Counter</option>
                    <option value="UPI_GPAY">UPI / GPay</option>
                  </Select>
                </div>
              </div>

              {paymentMethod === "UPI_GPAY" ? (
                <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase text-zinc-600">
                      UPI UTR / Transaction Reference (Optional)
                    </label>
                    <input
                      type="text"
                      value={upiRef}
                      onChange={(e) => setUpiRef(e.target.value)}
                      placeholder="Optional UTR / GPay Ref..."
                      className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-sm"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => setVerifyNow((prev) => !prev)}
                    className={`inline-flex w-full items-center justify-center gap-2 rounded-lg border px-4 py-2 text-xs font-semibold ${
                      verifyNow
                        ? "border-emerald-600 bg-emerald-600 text-white shadow-sm"
                        : "border-zinc-300 bg-white text-[#171717] hover:bg-zinc-50"
                    }`}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    {verifyNow
                      ? "UPI Payment Confirmed (Mark PAID Immediately)"
                      : "Confirm UPI Payment Received"}
                  </button>
                </div>
              ) : null}

              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">Notes</label>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional receipt notes..."
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-3 border-t border-[#E5E7EB] pt-4">
                <button
                  type="button"
                  onClick={() => setCollectOpen(false)}
                  className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={collectMutation.isPending}
                  className="rounded-xl bg-[#E52424] px-5 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {collectMutation.isPending ? "Recording..." : "Record Payment"}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {/* Verify UPI Modal */}
      {verifyTarget ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-[#171717]">Confirm UPI / GPay Payment</h3>
            <p className="mt-1 text-xs text-zinc-500">
              Receipt {verifyTarget.receipt_number} &middot; {verifyTarget.customer_name} &middot;{" "}
              {formatCurrency(verifyTarget.amount)}
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  UPI Transaction Ref (Optional)
                </label>
                <input
                  type="text"
                  value={verifyUpiRef}
                  onChange={(e) => setVerifyUpiRef(e.target.value)}
                  placeholder="Optional UTR / GPay Transaction ID"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 font-mono text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Confirmation Note (Optional)
                </label>
                <input
                  type="text"
                  value={verifyNotes}
                  onChange={(e) => setVerifyNotes(e.target.value)}
                  placeholder="Confirmed on counter UPI app"
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setVerifyTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={verifyMutation.isPending}
                onClick={() =>
                  verifyMutation.mutate({
                    paymentId: verifyTarget.id,
                    upi_transaction_ref: verifyUpiRef.trim() || undefined,
                    notes: verifyNotes.trim() || undefined,
                  })
                }
                className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {verifyMutation.isPending ? "Confirming..." : "Confirm UPI Payment Received"}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {/* Admin Refund Modal */}
      {refundTarget ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-2xl">
            <h3 className="text-base font-bold text-rose-700">Issue Admin Refund</h3>
            <p className="mt-1 text-xs text-zinc-500">
              Receipt {refundTarget.receipt_number} &middot; Paid:{" "}
              {formatCurrency(refundTarget.amount)}
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Refund Amount (INR)
                </label>
                <input
                  type="number"
                  min="0.01"
                  max={refundTarget.amount}
                  step="0.01"
                  value={refundAmount}
                  onChange={(e) => setRefundAmount(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm font-semibold"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-zinc-500">
                  Mandatory Audit Reason *
                </label>
                <textarea
                  rows={2}
                  value={refundReason}
                  onChange={(e) => setRefundReason(e.target.value)}
                  placeholder="Reason for refund (recorded in immutable audit log)..."
                  className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRefundTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={refundReason.trim().length < 3 || refundMutation.isPending}
                onClick={() =>
                  refundMutation.mutate({
                    paymentId: refundTarget.id,
                    refund_amount: refundAmount ? Number(refundAmount) : undefined,
                    reason: refundReason.trim(),
                  })
                }
                className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
              >
                {refundMutation.isPending ? "Refunding..." : "Confirm Refund"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
