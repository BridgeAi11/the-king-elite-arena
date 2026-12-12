import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Phone, UserCheck, X } from "lucide-react";
import { customerService } from "../../services/customerService";
import { extractApiError } from "../../utils/format";
import type { Customer, CustomerStatus, DuplicateMobileDetail } from "../../types/facility";
import { Select } from "../../components/ui/Select";

interface CustomerFormModalProps {
  open: boolean;
  editingCustomer: Customer | null;
  onClose: () => void;
  onSaved: (customer: Customer, reused: boolean) => void;
}

function normalizePhone(raw: string): string {
  return raw.replace(/[\s\-().]/g, "").trim();
}

export function CustomerFormModal({
  open,
  editingCustomer,
  onClose,
  onSaved,
}: CustomerFormModalProps) {
  const [fullName, setFullName] = useState("");
  const [mobileNumber, setMobileNumber] = useState("");
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<CustomerStatus>("ACTIVE");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [duplicateCustomer, setDuplicateCustomer] = useState<Customer | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const normalizedMobile = useMemo(() => normalizePhone(mobileNumber), [mobileNumber]);
  const isValidMobileFormat = useMemo(
    () => /^\+?\d{7,15}$/.test(normalizedMobile),
    [normalizedMobile]
  );

  // Proactive duplicate mobile check during new registration before submit
  const [debouncedMobile, setDebouncedMobile] = useState("");
  useEffect(() => {
    if (!open || editingCustomer) {
      setDebouncedMobile("");
      return;
    }
    if (!isValidMobileFormat || normalizedMobile.length < 7) {
      setDebouncedMobile("");
      return;
    }
    const timer = window.setTimeout(() => setDebouncedMobile(normalizedMobile), 300);
    return () => window.clearTimeout(timer);
  }, [open, editingCustomer, normalizedMobile, isValidMobileFormat]);

  const duplicateLookupQuery = useQuery({
    queryKey: ["customers", "duplicate-check", debouncedMobile],
    queryFn: () => customerService.listCustomers({ search: debouncedMobile }),
    enabled: Boolean(open && !editingCustomer && debouncedMobile.length >= 7),
  });

  const liveMatchedDuplicate = useMemo(() => {
    if (editingCustomer || !debouncedMobile) return null;
    const targetDigits = debouncedMobile.replace(/^\+/, "");
    return (
      (duplicateLookupQuery.data ?? []).find((c) => {
        const cand = normalizePhone(c.mobile_number).replace(/^\+/, "");
        return cand === targetDigits;
      }) ?? null
    );
  }, [editingCustomer, debouncedMobile, duplicateLookupQuery.data]);

  const effectiveDuplicate = duplicateCustomer ?? liveMatchedDuplicate;

  useEffect(() => {
    if (!open) return;
    setError(null);
    setDuplicateCustomer(null);
    if (editingCustomer) {
      setFullName(editingCustomer.full_name);
      setMobileNumber(editingCustomer.mobile_number);
      setEmail(editingCustomer.email ?? "");
      setStatus(editingCustomer.status);
      setNotes(editingCustomer.notes ?? "");
    } else {
      setFullName("");
      setMobileNumber("");
      setEmail("");
      setStatus("ACTIVE");
      setNotes("");
    }
  }, [open, editingCustomer]);

  if (!open) return null;

  const submitCustomer = async (reuseExisting = false) => {
    setError(null);
    setDuplicateCustomer(null);

    if (reuseExisting && effectiveDuplicate) {
      onSaved(effectiveDuplicate, true);
      return;
    }

    if (fullName.trim().length < 2) {
      setError("Full name must contain at least 2 characters.");
      return;
    }
    if (!isValidMobileFormat) {
      setError(
        "Enter a valid mobile number (7 to 15 digits, optional leading +, e.g. 9876543210)."
      );
      return;
    }
    if (email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid email address or leave the email field blank.");
      return;
    }

    setIsSubmitting(true);
    try {
      if (editingCustomer) {
        const updated = await customerService.updateCustomer(editingCustomer.id, {
          full_name: fullName.trim(),
          mobile_number: normalizedMobile,
          email: email.trim() || undefined,
          status,
          notes: notes.trim() || undefined,
        });
        onSaved(updated, false);
      } else {
        const created = await customerService.createCustomer({
          full_name: fullName.trim(),
          mobile_number: normalizedMobile,
          email: email.trim() || undefined,
          notes: notes.trim() || undefined,
          reuse_existing: reuseExisting,
        });
        onSaved(created, reuseExisting);
      }
    } catch (err: unknown) {
      const respDetail = (
        err as { response?: { status?: number; data?: { detail?: DuplicateMobileDetail | string } } }
      )?.response;
      if (
        respDetail?.status === 409 &&
        typeof respDetail.data?.detail === "object" &&
        respDetail.data.detail?.code === "DUPLICATE_MOBILE"
      ) {
        setDuplicateCustomer(respDetail.data.detail.existing_customer);
        setError(respDetail.data.detail.message);
      } else {
        setError(extractApiError(err, "Unable to save customer profile. Check the details and try again."));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 sm:p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="flex max-h-[92vh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <h2 className="text-base font-bold text-[#171717]">
              {editingCustomer ? "Edit Customer Profile" : "Register New Customer"}
            </h2>
            <p className="mt-0.5 text-xs text-[#4B5563]">
              Mobile numbers are checked against existing profiles to prevent duplicates.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="shrink-0 rounded-lg p-1.5 text-[#4B5563] hover:bg-[#F7F8FA] hover:text-[#171717]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitCustomer(false);
          }}
          className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6"
        >
          {error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
            </div>
          ) : null}

          {effectiveDuplicate ? (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
              <div className="flex items-start gap-2.5">
                <UserCheck className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <div className="min-w-0 flex-1">
                  <p className="font-bold">Existing Customer Found</p>
                  <p className="mt-1 text-xs text-amber-900">
                    <span className="font-semibold">{effectiveDuplicate.full_name}</span> (
                    {effectiveDuplicate.customer_code}) &middot; {effectiveDuplicate.mobile_number}
                  </p>
                  <p className="mt-0.5 text-[11px] text-amber-800">
                    Reuse this existing profile instead of creating a duplicate customer record.
                  </p>
                  <button
                    type="button"
                    disabled={isSubmitting}
                    onClick={() => submitCustomer(true)}
                    className="mt-3 inline-flex h-9 items-center gap-1.5 rounded-lg bg-amber-700 px-3.5 text-xs font-semibold text-white hover:bg-amber-800 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Reuse Existing Profile
                  </button>
                </div>
              </div>
            </div>
          ) : null}

          <div>
            <label htmlFor="cust-full-name" className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
              Full Name *
            </label>
            <input
              id="cust-full-name"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g., Rohan Deshmukh"
              className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] bg-white px-3.5 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-[#E52424]/15"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="cust-mobile" className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                Mobile Number *
              </label>
              <div className="relative mt-1.5">
                <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#4B5563]" />
                <input
                  id="cust-mobile"
                  type="tel"
                  required
                  value={mobileNumber}
                  onChange={(e) => {
                    setMobileNumber(e.target.value);
                    setDuplicateCustomer(null);
                  }}
                  placeholder="9876543210"
                  className="h-10 w-full rounded-lg border border-[#E5E7EB] bg-white pl-9 pr-3 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-[#E52424]/15"
                />
              </div>
              <p className="mt-1 text-[11px] text-[#4B5563]">
                7–15 digits (optional leading +)
              </p>
            </div>

            <div>
              <label htmlFor="cust-email" className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                Email (Optional)
              </label>
              <input
                id="cust-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="player@example.com"
                className="mt-1.5 h-10 w-full rounded-lg border border-[#E5E7EB] bg-white px-3.5 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-[#E52424]/15"
              />
            </div>
          </div>

          {editingCustomer ? (
            <div>
              <label htmlFor="cust-status" className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
                Customer Status
              </label>
              <Select
                id="cust-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as CustomerStatus)}
                className="mt-1.5 w-full rounded-lg border border-[#E5E7EB] bg-white px-3.5 py-2 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none"
              >
                <option value="ACTIVE">ACTIVE</option>
                <option value="INACTIVE">INACTIVE</option>
                <option value="SUSPENDED">SUSPENDED</option>
              </Select>
            </div>
          ) : null}

          <div>
            <label htmlFor="cust-notes" className="block text-xs font-semibold uppercase tracking-wide text-[#4B5563]">
              Notes (Optional)
            </label>
            <textarea
              id="cust-notes"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Playing preferences, medical/club remarks..."
              className="mt-1.5 w-full rounded-lg border border-[#E5E7EB] bg-white px-3.5 py-2 text-sm text-[#171717] focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-[#E52424]/15"
            />
          </div>

          <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onClose}
              className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA] disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-5 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {isSubmitting
                ? "Saving..."
                : editingCustomer
                  ? "Save Changes"
                  : "Register Customer"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
