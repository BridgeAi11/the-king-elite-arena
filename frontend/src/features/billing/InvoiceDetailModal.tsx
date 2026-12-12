import { useState } from "react";
import { Printer, Receipt, X } from "lucide-react";
import { billingService } from "../../services/billingService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatCurrency, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { InvoiceRecord } from "../../types/billing";

interface InvoiceDetailModalProps {
  invoice: InvoiceRecord | null;
  onClose: () => void;
}

const INVOICE_TONE: Record<string, "success" | "amber" | "indigo" | "slate" | "danger"> = {
  PAID: "success",
  PARTIALLY_PAID: "indigo",
  ISSUED: "amber",
  DRAFT: "slate",
  CANCELLED: "danger",
};

export function InvoiceDetailModal({ invoice, onClose }: InvoiceDetailModalProps) {
  const { showToast } = useToast();
  const [printing, setPrinting] = useState(false);

  if (!invoice) return null;

  const handlePrint = async () => {
    setPrinting(true);
    try {
      const html = await billingService.getPrintableInvoiceHtml(invoice.id);
      const printWindow = window.open("", "_blank", "width=840,height=920");
      if (!printWindow) {
        showToast("Popup blocked. Allow popups to open printable invoice.", "error");
        return;
      }
      printWindow.document.open();
      printWindow.document.write(html);
      printWindow.document.close();
      printWindow.focus();
      setTimeout(() => printWindow.print(), 250);
    } catch (err) {
      showToast(extractApiError(err, "Failed to load printable invoice."), "error");
    } finally {
      setPrinting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-xl border border-[#E5E7EB] bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Receipt className="h-5 w-5 text-[#E52424]" />
            <div>
              <h3 className="text-base font-bold text-[#171717]">{invoice.invoice_number}</h3>
              <p className="text-xs text-zinc-500">
                Issued {formatDateTime(invoice.issued_at)} &middot; {invoice.customer_name} (
                {invoice.customer_mobile})
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <StatusBadge
              label={invoice.invoice_status}
              tone={INVOICE_TONE[invoice.invoice_status] ?? "slate"}
            />
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          <div className="overflow-hidden rounded-xl border border-[#E5E7EB]">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                <tr>
                  <th className="px-4 py-2.5">Item &amp; Description</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5 text-right">Qty / Mins</th>
                  <th className="px-4 py-2.5 text-right">Unit Price</th>
                  <th className="px-4 py-2.5 text-right">Line Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {invoice.items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-2.5 font-medium text-[#171717]">{item.description}</td>
                    <td className="px-4 py-2.5 text-xs text-zinc-500">{item.item_type}</td>
                    <td className="px-4 py-2.5 text-right text-xs text-[#525252]">
                      {item.quantity}
                      {item.duration_minutes ? ` (${item.duration_minutes}m)` : ""}
                    </td>
                    <td className="px-4 py-2.5 text-right text-xs text-[#525252]">
                      {formatCurrency(item.unit_price)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-semibold text-[#171717]">
                      {formatCurrency(item.line_total)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="ml-auto max-w-xs space-y-2 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-4 text-sm">
            <div className="flex justify-between text-[#525252]">
              <span>Subtotal</span>
              <span>{formatCurrency(invoice.subtotal_amount)}</span>
            </div>
            <div className="flex justify-between text-[#525252]">
              <span>Discount</span>
              <span>-{formatCurrency(invoice.discount_amount)}</span>
            </div>
            <div className="flex justify-between border-t border-[#E5E7EB] pt-2 font-bold text-[#171717]">
              <span>Total</span>
              <span>{formatCurrency(invoice.total_amount)}</span>
            </div>
            <div className="flex justify-between text-emerald-700">
              <span>Paid</span>
              <span>{formatCurrency(invoice.paid_amount)}</span>
            </div>
            <div className="flex justify-between font-semibold text-amber-700">
              <span>Balance Due</span>
              <span>{formatCurrency(invoice.balance_due)}</span>
            </div>
          </div>

          {invoice.notes ? (
            <p className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-3 text-xs text-[#525252]">
              Notes: {invoice.notes}
            </p>
          ) : null}
        </div>

        <div className="flex justify-end gap-3 border-t border-[#E5E7EB] px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700"
          >
            Close
          </button>
          <button
            type="button"
            disabled={printing}
            onClick={handlePrint}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
          >
            <Printer className="h-4 w-4" />
            {printing ? "Loading Print View..." : "Print Invoice"}
          </button>
        </div>
      </div>
    </div>
  );
}
