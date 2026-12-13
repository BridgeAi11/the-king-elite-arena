import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Eye, Plus, Search, ShieldCheck, UserCheck, X, XCircle } from "lucide-react";
import { billingService } from "../../services/billingService";
import { customerService } from "../../services/customerService";
import { facilityService } from "../../services/facilityService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatCurrency, formatDate } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { MembershipDetailDrawer } from "../../features/memberships/MembershipDetailDrawer";
import type { CustomerMembership, PaymentMethod } from "../../types/billing";
import { Select } from "../../components/ui/Select";

function AssignMembershipModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [custSearch, setCustSearch] = useState("");
  const [customerId, setCustomerId] = useState("");
  const [planId, setPlanId] = useState("");
  const [collectPayment, setCollectPayment] = useState(true);
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>("CASH");
  const [upiRef, setUpiRef] = useState("");
  const [confirmUpiReceived, setConfirmUpiReceived] = useState(false);
  const [aadhaarNumber, setAadhaarNumber] = useState("");
  const [aadhaarConsent, setAadhaarConsent] = useState(false);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  const customersQuery = useQuery({
    queryKey: ["customers", "membership-assign", custSearch],
    queryFn: () => customerService.listCustomers({ search: custSearch.trim() || undefined, status: "ACTIVE" }),
    enabled: open,
  });

  const plansQuery = useQuery({
    queryKey: ["membership-plans", "active"],
    queryFn: () => billingService.listPlans({ active_only: true }),
    enabled: open,
  });

  useEffect(() => {
    if (!open) return;
    setCustSearch("");
    setCustomerId("");
    setPlanId("");
    setCollectPayment(true);
    setPaymentMethod("CASH");
    setUpiRef("");
    setConfirmUpiReceived(false);
    setAadhaarNumber("");
    setAadhaarConsent(false);
    setNotes("");
    setError(null);
  }, [open]);

  const plans = plansQuery.data ?? [];
  useEffect(() => {
    if (open && plans.length > 0 && !planId) {
      setPlanId(plans[0].id);
    }
  }, [open, plans, planId]);

  const assignMutation = useMutation({
    mutationFn: billingService.assignMembership,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      queryClient.invalidateQueries({ queryKey: ["payments"] });
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      queryClient.invalidateQueries({ queryKey: ["revenue-report"] });
      queryClient.invalidateQueries({ queryKey: ["membership-summary"] });
      showToast(`Assigned ${created.plan_name} to ${created.customer_name}.`, "success");
      onClose();
    },
    onError: (err) => setError(extractApiError(err, "Failed to assign membership.")),
  });

  if (!open) return null;

  const selectedPlan = plans.find((p) => p.id === planId);
  const selectedCustomer = (customersQuery.data ?? []).find((c) => c.id === customerId) ?? null;
  const cleanedAadhaar = aadhaarNumber.replace(/[\s-]/g, "").trim();

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true">
      <div className="flex max-h-[92vh] w-full max-w-lg flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <h3 className="text-base font-bold text-[#171717]">Assign Customer Membership</h3>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            if (!customerId || !planId) {
              setError("Select both customer and membership plan.");
              return;
            }
            if (collectPayment && paymentMethod === "UPI_GPAY" && !confirmUpiReceived) {
              setError("Click 'Confirm UPI Payment Received' after confirming payment from the customer.");
              return;
            }
            if (cleanedAadhaar.length > 0) {
              if (!/^\d{12}$/.test(cleanedAadhaar)) {
                setError("Optional Aadhaar must contain exactly 12 numeric digits.");
                return;
              }
              if (!aadhaarConsent) {
                setError("Customer consent is required before storing optional Aadhaar.");
                return;
              }
            }
            assignMutation.mutate({
              customer_id: customerId,
              plan_id: planId,
              collect_payment: collectPayment,
              payment_method: paymentMethod,
              upi_transaction_ref:
                paymentMethod === "UPI_GPAY" && upiRef.trim() ? upiRef.trim() : undefined,
              upi_verified: paymentMethod === "UPI_GPAY" ? confirmUpiReceived : false,
              confirm_upi_received:
                paymentMethod === "UPI_GPAY" ? confirmUpiReceived : undefined,
              ...(cleanedAadhaar
                ? {
                    aadhaar_number: cleanedAadhaar,
                    aadhaar_consent: aadhaarConsent,
                  }
                : {}),
              notes: notes.trim() || undefined,
            });
          }}
          className="flex-1 space-y-4 overflow-y-auto p-6"
        >
          {error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          ) : null}

          <div>
            <label className="block text-xs font-semibold uppercase text-zinc-500">Customer</label>
            <input
              type="text"
              value={custSearch}
              onChange={(e) => setCustSearch(e.target.value)}
              placeholder="Filter customer by name/mobile..."
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-1.5 text-sm"
            />
            <Select
              required
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="mt-2 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select customer...</option>
              {(customersQuery.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code} · {c.mobile_number})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-zinc-500">Membership Plan</label>
            <Select
              required
              value={planId}
              onChange={(e) => setPlanId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.sport_name}) — {formatCurrency(p.price)} / {Number(p.included_hours)}h actual
                  {Number(p.grace_hours ?? 0) > 0
                    ? ` + ${Number(p.grace_hours)}h grace (${Number(p.total_available_hours)}h total)`
                    : ""}
                </option>
              ))}
            </Select>
          </div>

          <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 space-y-3">
            <label className="inline-flex items-center gap-2 text-sm font-medium text-zinc-800">
              <input
                type="checkbox"
                checked={collectPayment}
                onChange={(e) => setCollectPayment(e.target.checked)}
                className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
              />
              Record Counter Payment Now ({selectedPlan ? formatCurrency(selectedPlan.price) : "—"})
            </label>

            {collectPayment ? (
              <div className="space-y-2">
                <Select
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value as PaymentMethod)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="CASH">Cash (Immediate PAID)</option>
                  <option value="UPI_GPAY">UPI / GPay</option>
                </Select>

                {paymentMethod === "UPI_GPAY" ? (
                  <div className="space-y-2 rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
                    <input
                      type="text"
                      value={upiRef}
                      onChange={(e) => setUpiRef(e.target.value)}
                      placeholder="UTR / Transaction Reference (Optional)"
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() => setConfirmUpiReceived((prev) => !prev)}
                      className={`inline-flex w-full items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold ${
                        confirmUpiReceived
                          ? "border-emerald-600 bg-emerald-600 text-white shadow-sm"
                          : "border-zinc-300 bg-white text-[#171717] hover:bg-zinc-50"
                      }`}
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      {confirmUpiReceived
                        ? "UPI Payment Confirmed (Activate & Mark PAID)"
                        : "Confirm UPI Payment Received"}
                    </button>
                    <p className="text-[11px] text-zinc-600">
                      UTR is optional. Confirm UPI receipt from the customer to activate membership immediately.
                    </p>
                  </div>
                ) : null}
              </div>
            ) : (
              <p className="text-xs text-amber-700">
                Membership will be created in PENDING_PAYMENT state until paid at the counter.
              </p>
            )}
          </div>

          <div className="space-y-2 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-3.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#171717]">
                <ShieldCheck className="h-4 w-4 text-[#E52424]" />
                Optional Aadhaar (Not Required)
              </span>
              {selectedCustomer?.has_aadhaar && selectedCustomer.aadhaar_masked ? (
                <span className="font-mono text-[11px] font-semibold text-emerald-700">
                  On file: {selectedCustomer.aadhaar_masked}
                </span>
              ) : null}
            </div>
            <input
              type="text"
              inputMode="numeric"
              maxLength={14}
              value={aadhaarNumber}
              onChange={(e) => setAadhaarNumber(e.target.value)}
              placeholder={
                selectedCustomer?.has_aadhaar
                  ? "Optional: enter 12 digits to update"
                  : "Optional 12-digit Aadhaar (leave blank to skip)"
              }
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs"
            />
            {cleanedAadhaar.length > 0 ? (
              <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-zinc-200 bg-white p-2 text-[11px] text-zinc-700">
                <input
                  type="checkbox"
                  checked={aadhaarConsent}
                  onChange={(e) => setAadhaarConsent(e.target.checked)}
                  className="mt-0.5 h-3.5 w-3.5 rounded border-zinc-300 text-[#E52424]"
                />
                <span>
                  Customer consents to encrypted Aadhaar storage solely for optional membership KYC
                  (masked as XXXX XXXX 1234; never used for biometric matching or UIDAI checks).
                </span>
              </label>
            ) : null}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-zinc-500">Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-3 border-t border-[#E5E7EB] pt-4">
            <button type="button" onClick={onClose} className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700">
              Cancel
            </button>
            <button
              type="submit"
              disabled={assignMutation.isPending}
              className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {assignMutation.isPending ? "Assigning..." : "Assign Membership"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function CustomerMembershipsPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [sportFilter, setSportFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(0);
  const pageSize = 20;

  const [assignOpen, setAssignOpen] = useState(false);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<CustomerMembership | null>(null);

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
  });

  const membershipsQuery = useQuery({
    queryKey: ["memberships", search, sportFilter, statusFilter, page],
    queryFn: () =>
      billingService.listMemberships({
        search: search.trim() || undefined,
        sport_id: sportFilter || undefined,
        status: statusFilter || undefined,
        limit: pageSize,
        offset: page * pageSize,
      }),
  });

  const cancelMutation = useMutation({
    mutationFn: (id: string) => billingService.cancelMembership(id, "Cancelled by staff/admin"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      showToast("Membership cancelled.", "success");
      setCancelTarget(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const rows = membershipsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Customer Memberships</h2>
          <p className="text-sm text-zinc-500">
            Individual sport wallets. Group members never share membership balances.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setAssignOpen(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
        >
          <Plus className="h-4 w-4" />
          Assign Membership
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm md:grid-cols-4">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            placeholder="Search customer name, phone, CUST ID, or plan..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-10 pr-3.5 text-sm"
          />
        </div>
        <Select
          value={sportFilter}
          onChange={(e) => {
            setSportFilter(e.target.value);
            setPage(0);
          }}
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Sports</option>
          {(sportsQuery.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
        <Select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(0);
          }}
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="PENDING_PAYMENT">Pending Payment</option>
          <option value="EXHAUSTED">Exhausted</option>
          <option value="EXPIRED">Expired</option>
          <option value="CANCELLED">Cancelled</option>
        </Select>
      </div>

      {membershipsQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading memberships...
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={UserCheck}
          title="No memberships found"
          description="Assign a Badminton or Pickleball plan to a customer to create an individual wallet."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Plan &amp; Sport</th>
                  <th className="px-4 py-3.5">Remaining</th>
                  <th className="px-4 py-3.5">Expiry</th>
                  <th className="px-4 py-3.5">Payment</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {rows.map((m) => (
                  <tr key={m.id} className="hover:bg-zinc-50/70">
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-[#171717]">{m.customer_name}</div>
                      <div className="text-xs text-zinc-500">
                        {m.customer_code} &middot; {m.mobile_number}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-medium text-[#171717]">{m.plan_name}</div>
                      <div className="text-xs text-zinc-500">
                        {m.sport_name} &middot; {formatCurrency(m.plan_price)}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-bold text-emerald-700">
                        {m.total_remaining_hours_display ?? m.remaining_hours_display}
                      </div>
                      <div className="text-xs text-zinc-500">
                        Actual: {m.remaining_hours_display}
                        {(m.grace_total_seconds ?? 0) > 0
                          ? ` · Grace: ${m.grace_remaining_hours_display ?? "0m"}`
                          : ""}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-[#525252]">{formatDate(m.expiry_date)}</td>
                    <td className="px-4 py-3.5">
                      <StatusBadge
                        label={m.payment_status}
                        tone={m.payment_status === "PAID" ? "success" : "amber"}
                      />
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge
                        label={m.status}
                        tone={
                          m.status === "ACTIVE"
                            ? "success"
                            : m.status === "PENDING_PAYMENT"
                              ? "amber"
                              : "danger"
                        }
                      />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailId(m.id)}
                          title="View wallet & ledger"
                          className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        {(m.status === "ACTIVE" || m.status === "PENDING_PAYMENT") && (
                          <button
                            type="button"
                            onClick={() => setCancelTarget(m)}
                            title="Cancel membership"
                            className="rounded-lg border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"
                          >
                            <XCircle className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-[#E5E7EB] px-4 py-3 text-xs text-[#525252]">
            <span>Page {page + 1}</span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={rows.length < pageSize}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      <AssignMembershipModal open={assignOpen} onClose={() => setAssignOpen(false)} />
      <MembershipDetailDrawer membershipId={detailId} onClose={() => setDetailId(null)} />
      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel Customer Membership"
        description={`Cancel ${cancelTarget?.customer_name}'s ${cancelTarget?.plan_name} membership?`}
        confirmLabel="Cancel Membership"
        variant="danger"
        isPending={cancelMutation.isPending}
        onCancel={() => setCancelTarget(null)}
        onConfirm={() => {
          if (cancelTarget) cancelMutation.mutate(cancelTarget.id);
        }}
      />
    </div>
  );
}
