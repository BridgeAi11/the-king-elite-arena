import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { History, Search } from "lucide-react";
import { sessionService } from "../../services/sessionService";
import { extractApiError, formatDateTime } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { Select } from "../../components/ui/Select";

export function AttendancePage() {
  const [eventType, setEventType] = useState("");
  const [search, setSearch] = useState("");

  const attendanceQuery = useQuery({
    queryKey: ["attendance", eventType],
    queryFn: () =>
      sessionService.listAttendance({
        event_type: eventType || undefined,
      }),
    refetchInterval: 10000,
  });

  const events = (attendanceQuery.data ?? []).filter((ev) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      ev.customer_name.toLowerCase().includes(q) ||
      ev.customer_code.toLowerCase().includes(q) ||
      (ev.session_code ?? "").toLowerCase().includes(q) ||
      (ev.reason ?? "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-[#171717]">Attendance &amp; Correction History</h2>
        <p className="text-sm text-zinc-500">
          Immutable log of all player check-ins, pauses, resumes, check-outs, manual corrections,
          and capacity overrides.
        </p>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by player, CUST ID, SES code, or reason..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-10 pr-3.5 text-sm"
          />
        </div>

        <Select
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          aria-label="Event type"
          wrapperClassName="w-full sm:w-52 shrink-0"
          className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Event Types</option>
          <option value="CHECK_IN">Check-In</option>
          <option value="CHECK_OUT">Check-Out</option>
          <option value="PAUSE">Pause</option>
          <option value="RESUME">Resume</option>
          <option value="MANUAL_CORRECTION">Manual Correction</option>
          <option value="ADMIN_OVERRIDE">Admin Override</option>
        </Select>
      </div>

      {attendanceQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading attendance history...
        </div>
      ) : attendanceQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(attendanceQuery.error)}
        </div>
      ) : events.length === 0 ? (
        <EmptyState
          icon={History}
          title="No attendance events recorded"
          description="Events appear automatically whenever players check in, pause, resume, or check out."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-4 py-3.5">Timestamp (IST)</th>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Session</th>
                  <th className="px-4 py-3.5">Event</th>
                  <th className="px-4 py-3.5">Verification</th>
                  <th className="px-4 py-3.5">Staff / Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-zinc-50/70">
                    <td className="px-4 py-3.5 text-xs text-[#525252]">
                      {formatDateTime(ev.event_timestamp)}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-[#171717]">{ev.customer_name}</div>
                      <div className="text-xs text-zinc-500">{ev.customer_code}</div>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs text-red-700">
                      {ev.session_code || "—"}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge
                        label={ev.event_type}
                        tone={
                          ev.event_type === "MANUAL_CORRECTION" || ev.event_type === "ADMIN_OVERRIDE"
                            ? "amber"
                            : ev.event_type === "CHECK_IN" || ev.event_type === "RESUME"
                              ? "success"
                              : "indigo"
                        }
                      />
                    </td>
                    <td className="px-4 py-3.5 text-xs text-[#525252]">{ev.verification_mode}</td>
                    <td className="px-4 py-3.5 text-xs text-[#525252]">
                      {ev.recorded_by_name ? <span className="font-medium">{ev.recorded_by_name}</span> : null}
                      {ev.reason ? <p className="mt-0.5 text-zinc-500">{ev.reason}</p> : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
