import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileText, RefreshCw, Search } from "lucide-react";
import { apiClient } from "../../services/api";
import { extractApiError, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { Select } from "../../components/ui/Select";

interface AuditLogEntry {
  id: string;
  actor_user_id: string | null;
  actor_name: string | null;
  actor_role: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  ip_address: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

const PAGE_SIZE = 25;

export function AuditLogsPage() {
  const [search, setSearch] = useState("");
  const [resourceFilter, setResourceFilter] = useState("");
  const [page, setPage] = useState(0);

  const logsQuery = useQuery({
    queryKey: ["audit-logs", search, resourceFilter, page],
    queryFn: async () => {
      const { data } = await apiClient.get<AuditLogEntry[]>("/audit-logs", {
        params: {
          search: search.trim() || undefined,
          resource_type: resourceFilter || undefined,
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
        },
      });
      return data;
    },
  });

  const logs = logsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Security &amp; Operations Audit Logs</h2>
          <p className="text-sm text-zinc-500">
            Immutable trail of authentication, payment, refund, capacity override, biometric, and
            notification events.
          </p>
        </div>
        <button
          type="button"
          onClick={() => logsQuery.refetch()}
          className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            placeholder="Search action, resource type, resource ID, or IP address..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <Select
          value={resourceFilter}
          onChange={(e) => {
            setResourceFilter(e.target.value);
            setPage(0);
          }}
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Resource Types</option>
          <option value="user">user</option>
          <option value="customer">customer</option>
          <option value="booking">booking</option>
          <option value="playing_session">playing_session</option>
          <option value="facility_capacity">facility_capacity</option>
          <option value="customer_membership">customer_membership</option>
          <option value="payment">payment</option>
          <option value="invoice">invoice</option>
          <option value="biometric">biometric</option>
          <option value="biometric_device">biometric_device</option>
          <option value="notification">notification</option>
        </Select>
      </div>

      <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
        {logsQuery.isLoading ? (
          <div className="p-8 text-center text-sm text-zinc-500">Loading audit trail...</div>
        ) : logsQuery.isError ? (
          <div className="p-8 text-center text-sm text-rose-600">
            {extractApiError(logsQuery.error, "Failed to load audit logs.")}
          </div>
        ) : logs.length === 0 ? (
          <div className="p-10 text-center text-sm text-zinc-500">
            No audit records matched your filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase text-zinc-500">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Actor &amp; IP</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {logs.map((entry) => (
                  <tr key={entry.id} className="hover:bg-zinc-50/70">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-[#525252]">
                      {formatDateTime(entry.created_at)}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <p className="font-semibold text-[#171717]">
                        {entry.actor_name || "System / Unauthenticated"}
                      </p>
                      <p className="text-zinc-500">
                        {entry.actor_role || "—"} &middot; {entry.ip_address || "internal"}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        label={entry.action}
                        tone={
                          entry.action.includes("FAILED") || entry.action.includes("REFUND")
                            ? "danger"
                            : entry.action.includes("OVERRIDE") || entry.action.includes("CORRECT")
                              ? "amber"
                              : "indigo"
                        }
                      />
                    </td>
                    <td className="px-4 py-3 text-xs text-[#525252]">
                      <span className="inline-flex items-center gap-1 font-medium text-zinc-800">
                        <FileText className="h-3.5 w-3.5 text-zinc-400" />
                        {entry.resource_type}
                      </span>
                      {entry.resource_id ? (
                        <p className="font-mono text-[11px] text-zinc-400">
                          {entry.resource_id.slice(0, 18)}
                        </p>
                      ) : null}
                    </td>
                    <td className="max-w-md px-4 py-3 font-mono text-[11px] text-[#525252]">
                      <span className="line-clamp-2">{JSON.stringify(entry.details)}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-[#E5E7EB] px-4 py-3 text-xs text-zinc-500">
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
              disabled={logs.length < PAGE_SIZE}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-zinc-300 px-3 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
