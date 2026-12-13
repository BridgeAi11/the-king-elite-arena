import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CalendarDays, CreditCard, ShieldCheck, Trash2, UsersRound, X } from "lucide-react";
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

interface CustomerDetailDrawerProps {
  customerId: string | null;
  onClose: () => void;
}

export function CustomerDetailDrawer({ customerId, onClose }: CustomerDetailDrawerProps) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const historyQuery = useQuery({
    queryKey: ["customer-history", customerId],
    queryFn: () => customerService.getCustomerHistory(customerId!),
    enabled: Boolean(customerId),
  });

  const deleteAadhaarMutation = useMutation({
    mutationFn: () => customerService.deleteCustomerAadhaar(customerId!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["customer-history", customerId] });
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      showToast("Optional Aadhaar data removed from customer profile.", "success");
    },
    onError: (err) => showToast(extractApiError(err, "Failed to remove Aadhaar data."), "error"),
  });

  if (!customerId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
      <div className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div>
            <h2 className="text-base font-bold text-[#171717]">Customer 360° Profile</h2>
            <p className="text-xs text-zinc-500">
              Individual bookings, group bookings, memberships, and payments
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-[#525252]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {historyQuery.isLoading ? (
            <p className="text-sm text-zinc-500">Loading customer history...</p>
          ) : historyQuery.isError ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              {extractApiError(historyQuery.error)}
            </div>
          ) : historyQuery.data ? (
            <>
              <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-lg font-bold text-[#171717]">
                        {historyQuery.data.customer.full_name}
                      </h3>
                      <StatusBadge
                        label={historyQuery.data.customer.status}
                        tone={historyQuery.data.customer.status === "ACTIVE" ? "success" : "danger"}
                      />
                    </div>
                    <p className="mt-1 text-xs font-medium text-zinc-500">
                      {historyQuery.data.customer.customer_code} &middot;{" "}
                      {historyQuery.data.customer.mobile_number}
                      {historyQuery.data.customer.email
                        ? ` · ${historyQuery.data.customer.email}`
                        : ""}
                    </p>
                    <p className="mt-1 text-xs text-zinc-500">
                      Registered {formatDateTime(historyQuery.data.customer.registration_date)}
                    </p>
                    {historyQuery.data.customer.has_aadhaar &&
                    historyQuery.data.customer.aadhaar_masked ? (
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 font-mono font-semibold text-emerald-800">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Aadhaar: {historyQuery.data.customer.aadhaar_masked}
                        </span>
                        <button
                          type="button"
                          disabled={deleteAadhaarMutation.isPending}
                          onClick={() => deleteAadhaarMutation.mutate()}
                          className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                        >
                          <Trash2 className="h-3 w-3" />
                          {deleteAadhaarMutation.isPending ? "Removing..." : "Remove"}
                        </button>
                      </div>
                    ) : null}
                  </div>
                </div>
                {historyQuery.data.customer.notes ? (
                  <p className="mt-3 rounded-lg bg-white px-3 py-2 text-xs text-[#525252]">
                    {historyQuery.data.customer.notes}
                  </p>
                ) : null}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-[#E5E7EB] p-3.5">
                  <p className="text-xs text-zinc-500">Individual</p>
                  <p className="mt-1 text-lg font-bold text-[#171717]">
                    {historyQuery.data.individual_bookings.length}
                  </p>
                </div>
                <div className="rounded-xl border border-[#E5E7EB] p-3.5">
                  <p className="text-xs text-zinc-500">Group Bookings</p>
                  <p className="mt-1 text-lg font-bold text-[#171717]">
                    {historyQuery.data.group_bookings.length}
                  </p>
                </div>
                <div className="rounded-xl border border-[#E5E7EB] p-3.5">
                  <p className="text-xs text-zinc-500">Booked Hours</p>
                  <p className="mt-1 text-lg font-bold text-[#171717]">
                    {formatMinutesAsHours(historyQuery.data.total_allocated_minutes)}
                  </p>
                </div>
                <div className="rounded-xl border border-[#E5E7EB] p-3.5">
                  <p className="text-xs text-zinc-500">Total Paid</p>
                  <p className="mt-1 text-lg font-bold text-[#171717]">
                    {formatCurrency(historyQuery.data.total_paid_amount)}
                  </p>
                </div>
              </div>

              <section>
                <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                  <CalendarDays className="h-4 w-4 text-[#E52424]" />
                  <span>Individual Booking History</span>
                </div>
                {historyQuery.data.individual_bookings.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-xs text-zinc-500">
                    No individual bookings recorded yet.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {historyQuery.data.individual_bookings.map((b) => (
                      <div
                        key={b.booking_id}
                        className="flex items-center justify-between rounded-xl border border-[#E5E7EB] p-3 text-xs"
                      >
                        <div>
                          <p className="font-semibold text-[#171717]">
                            {b.booking_reference} &middot; {b.sport_name}
                          </p>
                          <p className="text-zinc-500">
                            {formatDate(b.booking_date)} &middot;{" "}
                            {formatMinutesAsHours(b.participant_allocated_minutes)}
                          </p>
                        </div>
                        <div className="text-right">
                          <StatusBadge label={b.booking_status} tone="indigo" />
                          <p className="mt-1 font-semibold text-[#171717]">
                            {formatCurrency(b.total_amount)}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section>
                <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                  <UsersRound className="h-4 w-4 text-[#E52424]" />
                  <span>Group Booking History</span>
                </div>
                {historyQuery.data.group_bookings.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-xs text-zinc-500">
                    No group bookings recorded yet.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {historyQuery.data.group_bookings.map((b) => (
                      <div
                        key={b.booking_id}
                        className="flex items-center justify-between rounded-xl border border-[#E5E7EB] p-3 text-xs"
                      >
                        <div>
                          <p className="font-semibold text-[#171717]">
                            {b.booking_reference} &middot; {b.sport_name} ({b.total_participants} players)
                          </p>
                          <p className="text-zinc-500">
                            {formatDate(b.booking_date)} &middot; Own allowance:{" "}
                            {formatMinutesAsHours(b.participant_allocated_minutes)}
                          </p>
                        </div>
                        <div className="text-right">
                          <StatusBadge label={b.booking_status} tone="indigo" />
                          <p className="mt-1 font-semibold text-[#171717]">
                            {formatCurrency(b.total_amount)}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <section>
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                    <Award className="h-4 w-4 text-[#E52424]" />
                    <span>Memberships</span>
                  </div>
                  {historyQuery.data.memberships.length === 0 ? (
                    <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-xs text-zinc-500">
                      No memberships (available in Phase 4).
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {historyQuery.data.memberships.map((m) => (
                        <div key={m.id} className="rounded-xl border border-[#E5E7EB] p-3 text-xs">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <p className="font-semibold text-[#171717]">
                                {m.plan_name || "Membership"}
                                {m.sport_name ? ` · ${m.sport_name}` : ""}
                              </p>
                              <p className="mt-0.5 font-semibold text-emerald-700">
                                {m.total_remaining_hours_display ||
                                  m.remaining_hours_display ||
                                  formatMinutesAsHours(m.remaining_minutes)}{" "}
                                left
                              </p>
                              {(m.grace_total_seconds ?? 0) > 0 ? (
                                <p className="text-[11px] text-zinc-500">
                                  Actual: {m.remaining_hours_display || formatMinutesAsHours(m.remaining_minutes)} &middot; Grace:{" "}
                                  {m.grace_remaining_hours_display ?? "0m"}
                                </p>
                              ) : null}
                            </div>
                            <StatusBadge label={m.status} tone="indigo" />
                          </div>
                          <p className="mt-1 text-zinc-500">Expires {formatDate(m.expiry_date)}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                <section>
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                    <CreditCard className="h-4 w-4 text-[#E52424]" />
                    <span>Payments</span>
                  </div>
                  {historyQuery.data.payments.length === 0 ? (
                    <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-xs text-zinc-500">
                      No payments recorded yet (Phase 5).
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {historyQuery.data.payments.map((p) => (
                        <div key={p.id} className="rounded-xl border border-[#E5E7EB] p-3 text-xs">
                          <div className="flex justify-between font-semibold">
                            <span>{p.receipt_number}</span>
                            <span>{formatCurrency(p.amount)}</span>
                          </div>
                          <p className="mt-1 text-zinc-500">
                            {p.payment_method} &middot; {p.payment_status}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
