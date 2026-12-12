import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, FileText, Plus, Search, Trash2, X } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { billingService } from "../../services/billingService";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { facilityService } from "../../services/facilityService";
import { sessionService } from "../../services/sessionService";
import { extractApiError, formatCurrency, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { InvoiceDetailModal } from "../../features/billing/InvoiceDetailModal";
import type { InvoiceRecord } from "../../types/billing";
import { Select } from "../../components/ui/Select";

const INVOICE_TONE: Record<string, "success" | "amber" | "indigo" | "slate" | "danger"> = {
  PAID: "success",
  PARTIALLY_PAID: "indigo",
  ISSUED: "amber",
  DRAFT: "slate",
  CANCELLED: "danger",
};

const PAGE_SIZE = 15;

export function InvoicesPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(0);
  const [selectedInvoice, setSelectedInvoice] = useState<InvoiceRecord | null>(null);

  // Create invoice modal
  const [createOpen, setCreateOpen] = useState(false);
  const [customerId, setCustomerId] = useState("");
  const [bookingId, setBookingId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [membershipId, setMembershipId] = useState("");
  const [sportId, setSportId] = useState("");
  const [discountAmount, setDiscountAmount] = useState("0");
  const [notes, setNotes] = useState("");
  const [additionalItems, setAdditionalItems] = useState<
    Array<{ item_type: string; description: string; quantity: string; unit_price: string }>
  >([]);
  const [createError, setCreateError] = useState<string | null>(null);

  useEffect(() => {
    setPage(0);
  }, [search, statusFilter]);

  const invoicesQuery = useQuery({
    queryKey: ["invoices", search, statusFilter, page],
    queryFn: () =>
      billingService.listInvoices({
        search: search.trim() || undefined,
        invoice_status: statusFilter || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "invoices-modal"],
    queryFn: () => customerService.listCustomers({ status: "ACTIVE" }),
    enabled: createOpen,
  });

  const sportsQuery = useQuery({
    queryKey: ["sports", "invoices-modal"],
    queryFn: () => facilityService.listSports(),
    enabled: createOpen,
  });

  const bookingsQuery = useQuery({
    queryKey: ["bookings", "invoices-modal", customerId],
    queryFn: async () => {
      const all = await bookingService.listBookings();
      return all.filter(
        (b) =>
          b.primary_customer.id === customerId ||
          b.participants.some((p) => p.customer_id === customerId)
      );
    },
    enabled: createOpen && Boolean(customerId),
  });

  const sessionsQuery = useQuery({
    queryKey: ["sessions", "invoices-modal", customerId],
    queryFn: () => sessionService.listSessions({ customer_id: customerId }),
    enabled: createOpen && Boolean(customerId),
  });

  const membershipsQuery = useQuery({
    queryKey: ["memberships", "invoices-modal", customerId],
    queryFn: () => billingService.listMemberships({ customer_id: customerId }),
    enabled: createOpen && Boolean(customerId),
  });

  const createMutation = useMutation({
    mutationFn: billingService.createInvoice,
    onSuccess: (invoice) => {
      queryClient.invalidateQueries({ queryKey: ["invoices"] });
      showToast(`Invoice ${invoice.invoice_number} generated.`, "success");
      setCreateOpen(false);
      setSelectedInvoice(invoice);
    },
    onError: (err) => setCreateError(extractApiError(err, "Failed to create invoice.")),
  });

  const openCreateModal = () => {
    setCustomerId("");
    setBookingId("");
    setSessionId("");
    setMembershipId("");
    setSportId("");
    setDiscountAmount("0");
    setNotes("");
    setAdditionalItems([]);
    setCreateError(null);
    setCreateOpen(true);
  };

  const addExtraItem = () => {
    setAdditionalItems((prev) => [
      ...prev,
      { item_type: "ADDITIONAL_FEE", description: "Racket / Shuttle Rental", quantity: "1", unit_price: "50" },
    ]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError(null);
    if (!customerId) {
      setCreateError("Select a customer to issue the invoice.");
      return;
    }

    await createMutation.mutateAsync({
      customer_id: customerId,
      booking_id: bookingId || undefined,
      playing_session_id: sessionId || undefined,
      customer_membership_id: membershipId || undefined,
      sport_id: sportId || undefined,
      discount_amount: Number(discountAmount || 0),
      additional_items: additionalItems
        .filter((item) => item.description.trim() && Number(item.unit_price) > 0)
        .map((item) => ({
          item_type: item.item_type,
          description: item.description.trim(),
          quantity: Number(item.quantity || 1),
          unit_price: Number(item.unit_price),
        })),
      notes: notes.trim() || undefined,
    });
  };

  const invoices = invoicesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Invoices &amp; Billing Statements</h2>
          <p className="text-sm text-zinc-500">
            Generate itemized invoices with immutable snapshots for bookings, memberships, overtime,
            and equipment rentals.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
        >
          <Plus className="h-4 w-4" />
          Generate Invoice
        </button>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search invoice number, customer name, or mobile..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="ISSUED">ISSUED</option>
          <option value="PARTIALLY_PAID">PARTIALLY_PAID</option>
          <option value="PAID">PAID</option>
          <option value="CANCELLED">CANCELLED</option>
        </Select>
      </div>

      {/* Invoices table */}
      <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
        {invoicesQuery.isLoading ? (
          <div className="p-8 text-center text-sm text-zinc-500">Loading invoices...</div>
        ) : invoicesQuery.isError ? (
          <div className="p-8 text-center text-sm text-rose-600">
            {extractApiError(invoicesQuery.error, "Failed to load invoices.")}
          </div>
        ) : invoices.length === 0 ? (
          <div className="p-10 text-center text-sm text-zinc-500">
            No invoices found. Generate an invoice from a booking, session, membership, or custom
            line items.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                <tr>
                  <th className="px-4 py-3">Invoice #</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Line Items</th>
                  <th className="px-4 py-3">Total / Paid</th>
                  <th className="px-4 py-3">Balance Due</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">View / Print</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-zinc-50/70">
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-bold text-[#171717]">
                        {inv.invoice_number}
                      </p>
                      <p className="text-xs text-zinc-500">{formatDateTime(inv.issued_at)}</p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-[#171717]">{inv.customer_name}</p>
                      <p className="text-xs text-zinc-500">{inv.customer_mobile}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-[#525252]">
                      {inv.items.length} item(s)
                      {inv.sport_name ? ` · ${inv.sport_name}` : ""}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-bold text-[#171717]">{formatCurrency(inv.total_amount)}</p>
                      <p className="text-xs text-emerald-700">
                        Paid: {formatCurrency(inv.paid_amount)}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-semibold text-amber-700">
                      {formatCurrency(inv.balance_due)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        label={inv.invoice_status}
                        tone={INVOICE_TONE[inv.invoice_status] ?? "slate"}
                      />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedInvoice(inv)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-3 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                      >
                        <FileText className="h-3.5 w-3.5" />
                        Open / Print
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
          <span>
            Page {page + 1} ({invoices.length} items)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              className="rounded-lg border border-zinc-300 px-3 py-1 font-medium text-zinc-700 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={invoices.length < PAGE_SIZE}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-zinc-300 px-3 py-1 font-medium text-zinc-700 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Create Invoice Modal */}
      {createOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
              <h3 className="text-base font-bold text-[#171717]">Generate Itemized Invoice</h3>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-6">
              {createError ? (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  <span>{createError}</span>
                </div>
              ) : null}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Customer *
                  </label>
                  <Select
                    required
                    value={customerId}
                    onChange={(e) => {
                      setCustomerId(e.target.value);
                      setBookingId("");
                      setSessionId("");
                      setMembershipId("");
                    }}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select customer...</option>
                    {(customersQuery.data ?? []).map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.full_name} ({c.mobile_number})
                      </option>
                    ))}
                  </Select>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Sport (Optional)
                  </label>
                  <Select
                    value={sportId}
                    onChange={(e) => setSportId(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Auto / Not specified</option>
                    {(sportsQuery.data ?? []).map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              {customerId ? (
                <div className="grid grid-cols-1 gap-4 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 sm:grid-cols-3">
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-zinc-500">
                      Link Booking
                    </label>
                    <Select
                      value={bookingId}
                      onChange={(e) => setBookingId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      <option value="">None</option>
                      {(bookingsQuery.data ?? []).map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.booking_reference} ({formatCurrency(b.total_amount)})
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-zinc-500">
                      Link Session
                    </label>
                    <Select
                      value={sessionId}
                      onChange={(e) => setSessionId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      <option value="">None</option>
                      {(sessionsQuery.data ?? []).map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.session_code} ({s.sport_name})
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-zinc-500">
                      Link Membership
                    </label>
                    <Select
                      value={membershipId}
                      onChange={(e) => setMembershipId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      <option value="">None</option>
                      {(membershipsQuery.data ?? []).map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.plan_name} ({formatCurrency(m.plan_price)})
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>
              ) : null}

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <label className="text-xs font-semibold uppercase text-zinc-500">
                    Additional Line Items (Rentals / Penalties / Counter Fees)
                  </label>
                  <button
                    type="button"
                    onClick={addExtraItem}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add Line Item
                  </button>
                </div>

                {additionalItems.map((item, idx) => (
                  <div
                    key={idx}
                    className="mb-2 grid grid-cols-12 items-center gap-2 rounded-xl border border-[#E5E7EB] p-2"
                  >
                    <Select
                      value={item.item_type}
                      onChange={(e) =>
                        setAdditionalItems((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, item_type: e.target.value } : row
                          )
                        )
                      }
                      className="col-span-3 rounded-lg border border-zinc-300 bg-white px-2 py-1.5 text-xs"
                    >
                      <option value="ADDITIONAL_FEE">Additional Fee</option>
                      <option value="PENALTY">Penalty</option>
                      <option value="OVERTIME">Overtime</option>
                    </Select>
                    <input
                      type="text"
                      value={item.description}
                      onChange={(e) =>
                        setAdditionalItems((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, description: e.target.value } : row
                          )
                        )
                      }
                      placeholder="Description"
                      className="col-span-4 rounded-lg border border-zinc-300 px-2 py-1.5 text-xs"
                    />
                    <input
                      type="number"
                      min="1"
                      value={item.quantity}
                      onChange={(e) =>
                        setAdditionalItems((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, quantity: e.target.value } : row
                          )
                        )
                      }
                      className="col-span-2 rounded-lg border border-zinc-300 px-2 py-1.5 text-xs"
                    />
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      value={item.unit_price}
                      onChange={(e) =>
                        setAdditionalItems((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, unit_price: e.target.value } : row
                          )
                        )
                      }
                      className="col-span-2 rounded-lg border border-zinc-300 px-2 py-1.5 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setAdditionalItems((prev) => prev.filter((_, i) => i !== idx))
                      }
                      className="col-span-1 flex justify-center text-rose-500 hover:text-rose-700"
                      aria-label="Remove item"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Discount Amount (INR)
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={discountAmount}
                    onChange={(e) => setDiscountAmount(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-zinc-500">
                    Notes
                  </label>
                  <input
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Invoice remarks..."
                    className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-5 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {createMutation.isPending ? "Generating..." : "Issue Invoice"}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      <InvoiceDetailModal
        invoice={selectedInvoice}
        onClose={() => setSelectedInvoice(null)}
      />
    </div>
  );
}
