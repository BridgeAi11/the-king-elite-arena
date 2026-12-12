import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit2, Eye, GitMerge, Plus, Search, Users } from "lucide-react";
import { customerService } from "../../services/customerService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatDate } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { CustomerFormModal } from "../../features/customers/CustomerFormModal";
import { CustomerMergeModal } from "../../features/customers/CustomerMergeModal";
import { CustomerDetailDrawer } from "../../features/customers/CustomerDetailDrawer";
import type { Customer } from "../../types/facility";
import { Select } from "../../components/ui/Select";

export function CustomersPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [formOpen, setFormOpen] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null);
  const [mergeSource, setMergeSource] = useState<Customer | null>(null);
  const [mergeOpen, setMergeOpen] = useState(false);
  const [detailCustomerId, setDetailCustomerId] = useState<string | null>(null);

  const customersQuery = useQuery({
    queryKey: ["customers", search, statusFilter],
    queryFn: () =>
      customerService.listCustomers({
        search: search.trim() || undefined,
        status: statusFilter || undefined,
      }),
  });

  const customers = customersQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Customer Directory</h2>
          <p className="text-sm text-zinc-500">
            Search by name, mobile number, customer ID, or booking reference. Duplicate mobile
            profiles are automatically guarded.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setMergeSource(null);
              setMergeOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
          >
            <GitMerge className="h-4 w-4" />
            Merge Profiles
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingCustomer(null);
              setFormOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <Plus className="h-4 w-4" />
            Register Customer
          </button>
        </div>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by full name, mobile number, CUST-00001, or BK-2026-..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-10 pr-3.5 text-sm text-[#171717] focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20"
          />
        </div>
        <div className="flex items-center gap-2 w-full sm:w-auto shrink-0">
          <label htmlFor="customer-status-filter" className="text-xs font-medium text-zinc-500 shrink-0">
            Status:
          </label>
          <Select
            id="customer-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            wrapperClassName="w-full sm:w-44"
            className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm text-[#171717]"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
            <option value="SUSPENDED">Suspended</option>
          </Select>
        </div>
      </div>

      {customersQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading customers...
        </div>
      ) : customersQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(customersQuery.error, "Failed to load customers.")}
        </div>
      ) : customers.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No customers found"
          description="Register your first player profile or clear your search filter."
          action={
            <button
              type="button"
              onClick={() => {
                setEditingCustomer(null);
                setFormOpen(true);
              }}
              className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
            >
              Register Customer
            </button>
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-6 py-3.5">Customer ID</th>
                  <th className="px-6 py-3.5">Full Name</th>
                  <th className="px-6 py-3.5">Mobile Number</th>
                  <th className="px-6 py-3.5">Registered</th>
                  <th className="px-6 py-3.5">Biometric</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {customers.map((customer) => (
                  <tr key={customer.id} className="hover:bg-zinc-50/70">
                    <td className="px-6 py-4 font-mono text-xs font-semibold text-red-700">
                      {customer.customer_code}
                    </td>
                    <td className="px-6 py-4">
                      <div className="font-semibold text-[#171717]">{customer.full_name}</div>
                      {customer.email ? (
                        <div className="text-xs text-[#4B5563]">{customer.email}</div>
                      ) : null}
                    </td>
                    <td className="px-6 py-4 text-zinc-700">{customer.mobile_number}</td>
                    <td className="px-6 py-4 text-xs text-zinc-500">
                      {formatDate(customer.registration_date)}
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge
                        label={customer.biometric_status}
                        tone={customer.biometric_status === "ACTIVE" ? "success" : "slate"}
                      />
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge
                        label={customer.status}
                        tone={
                          customer.status === "ACTIVE"
                            ? "success"
                            : customer.status === "SUSPENDED"
                              ? "amber"
                              : "danger"
                        }
                      />
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailCustomerId(customer.id)}
                          title="View profile & history"
                          className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingCustomer(customer);
                            setFormOpen(true);
                          }}
                          title="Edit customer"
                          className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        >
                          <Edit2 className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setMergeSource(customer);
                            setMergeOpen(true);
                          }}
                          title="Merge duplicate profile"
                          className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        >
                          <GitMerge className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <CustomerFormModal
        open={formOpen}
        editingCustomer={editingCustomer}
        onClose={() => {
          setFormOpen(false);
          setEditingCustomer(null);
        }}
        onSaved={(saved, reused) => {
          queryClient.invalidateQueries({ queryKey: ["customers"] });
          showToast(
            reused
              ? `Reused existing profile for ${saved.full_name}.`
              : editingCustomer
                ? `Updated ${saved.full_name}.`
                : `Registered ${saved.full_name} (${saved.customer_code}).`,
           "success"
          );
          setFormOpen(false);
          setEditingCustomer(null);
        }}
      />

      <CustomerMergeModal
        open={mergeOpen}
        customers={customers}
        initialSource={mergeSource}
        onClose={() => {
          setMergeOpen(false);
          setMergeSource(null);
        }}
        onMerged={(target) => {
          queryClient.invalidateQueries({ queryKey: ["customers"] });
          showToast(`Merged duplicate profile into ${target.full_name}.`, "success");
          setMergeOpen(false);
          setMergeSource(null);
        }}
      />

      <CustomerDetailDrawer
        customerId={detailCustomerId}
        onClose={() => setDetailCustomerId(null)}
      />
    </div>
  );
}
