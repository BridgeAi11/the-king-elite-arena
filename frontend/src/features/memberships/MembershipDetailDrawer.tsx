import { useQuery } from "@tanstack/react-query";
import { Award, History, X } from "lucide-react";
import { billingService } from "../../services/billingService";
import { formatCurrency, formatDate, formatDateTime, formatHMS, formatMinutesAsHours } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";

interface MembershipDetailDrawerProps {
  membershipId: string | null;
  onClose: () => void;
}

export function MembershipDetailDrawer({ membershipId, onClose }: MembershipDetailDrawerProps) {
  const detailQuery = useQuery({
    queryKey: ["membership-detail", membershipId],
    queryFn: () => billingService.getMembership(membershipId!),
    enabled: Boolean(membershipId),
  });

  if (!membershipId) return null;

  const m = detailQuery.data;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <Award className="h-5 w-5 text-[#E52424]" />
            <div>
              <h2 className="text-base font-bold text-[#171717]">Membership Wallet Details</h2>
              <p className="text-xs text-zinc-500">Individual sport allowance &amp; immutable ledger</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {detailQuery.isLoading ? (
            <p className="text-sm text-zinc-500">Loading membership details...</p>
          ) : m ? (
            <>
              <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-lg font-bold text-[#171717]">{m.customer_name}</h3>
                    <p className="text-xs text-zinc-500">
                      {m.customer_code} &middot; {m.mobile_number}
                      {m.has_aadhaar && m.aadhaar_masked
                        ? ` · Aadhaar: ${m.aadhaar_masked}`
                        : ""}
                    </p>
                    <p className="mt-1 text-sm font-semibold text-red-700">
                      {m.plan_name} ({m.sport_name})
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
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
                    <StatusBadge
                      label={`Payment: ${m.payment_status}`}
                      tone={m.payment_status === "PAID" ? "success" : "amber"}
                    />
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl bg-white p-3.5 text-center text-xs">
                  <div>
                    <p className="text-zinc-500">Allocated</p>
                    <p className="mt-0.5 text-sm font-bold text-[#171717]">
                      {formatMinutesAsHours(m.total_minutes)}
                    </p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Used</p>
                    <p className="mt-0.5 text-sm font-bold text-[#171717]">
                      {typeof m.consumed_seconds === "number" && m.consumed_seconds % 60 !== 0
                        ? formatHMS(m.consumed_seconds)
                        : formatMinutesAsHours(m.consumed_minutes)}
                    </p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Remaining</p>
                    <p className="mt-0.5 text-sm font-bold text-emerald-700">
                      {m.remaining_hours_display}
                    </p>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <p className="text-zinc-500">Plan Snapshot Price</p>
                    <p className="font-semibold text-[#171717]">{formatCurrency(m.plan_price)}</p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Validity Window</p>
                    <p className="font-semibold text-[#171717]">
                      {formatDate(m.start_date)} &rarr; {formatDate(m.expiry_date)}
                    </p>
                  </div>
                </div>
              </div>

              <section>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                  <History className="h-4 w-4 text-[#E52424]" />
                  <span>Membership Transaction Ledger ({m.transactions.length})</span>
                </div>
                {m.transactions.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-[#E5E7EB] p-4 text-xs text-zinc-500">
                    No wallet transactions yet (awaiting payment verification).
                  </p>
                ) : (
                  <div className="space-y-2">
                    {m.transactions.map((tx) => (
                      <div key={tx.id} className="rounded-xl border border-[#E5E7EB] p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <StatusBadge
                            label={tx.transaction_type}
                            tone={(tx.seconds_delta ?? tx.minutes_delta) >= 0 ? "success" : "indigo"}
                          />
                          <span className="font-mono font-bold text-[#171717]">
                            {tx.duration_display
                              ? tx.duration_display
                              : tx.minutes_delta >= 0
                                ? `+${tx.minutes_delta} mins`
                                : `${tx.minutes_delta} mins`}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[#525252]">
                          Balance:{" "}
                          {typeof tx.balance_before_seconds === "number" &&
                          typeof tx.balance_after_seconds === "number" &&
                          (tx.balance_before_seconds % 60 !== 0 || tx.balance_after_seconds % 60 !== 0)
                            ? `${formatHMS(tx.balance_before_seconds)} → ${formatHMS(tx.balance_after_seconds)}`
                            : `${tx.balance_before_minutes}m → ${tx.balance_after_minutes}m`}{" "}
                          &middot; {formatDateTime(tx.created_at)}
                        </p>
                        {tx.notes ? <p className="mt-1 text-zinc-500">{tx.notes}</p> : null}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
