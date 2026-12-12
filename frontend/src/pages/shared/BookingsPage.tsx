import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, Eye, Plus, Search, UsersRound } from "lucide-react";
import { bookingService } from "../../services/bookingService";
import { facilityService } from "../../services/facilityService";
import {
  extractApiError,
  formatCurrency,
  formatDate,
  formatMinutesAsHours,
} from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { BookingCreateModal } from "../../features/bookings/BookingCreateModal";
import { BookingDetailModal } from "../../features/bookings/BookingDetailModal";
import type { BookingType } from "../../types/facility";
import { Select } from "../../components/ui/Select";

interface BookingsPageProps {
  defaultType?: "ALL" | BookingType;
}

export function BookingsPage({ defaultType = "ALL" }: BookingsPageProps) {
  const [search, setSearch] = useState("");
  const [sportFilter, setSportFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState(defaultType === "ALL" ? "" : defaultType);
  const [statusFilter, setStatusFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [detailBookingId, setDetailBookingId] = useState<string | null>(null);

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
  });

  const effectiveTypeFilter = defaultType === "GROUP" ? "GROUP" : typeFilter;

  const bookingsQuery = useQuery({
    queryKey: ["bookings", search, sportFilter, effectiveTypeFilter, statusFilter],
    queryFn: () =>
      bookingService.listBookings({
        search: search.trim() || undefined,
        sport_id: sportFilter || undefined,
        booking_type: effectiveTypeFilter || undefined,
        booking_status: statusFilter || undefined,
      }),
  });

  const bookings = bookingsQuery.data ?? [];
  const sports = sportsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">
            {defaultType === "GROUP" ? "Group Bookings" : "Shared-Facility Bookings"}
          </h2>
          <p className="text-sm text-zinc-500">
            Flexible playing-hour bookings with no court assignment. Each participant receives an
            independent session timer on check-in.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setCreateOpen(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
        >
          <Plus className="h-4 w-4" />
          {defaultType === "GROUP" ? "New Group Booking" : "New Booking"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm md:grid-cols-4">
        <div className="relative md:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search BK-2026-..., customer name, phone, or CUST ID..."
            className="w-full rounded-xl border border-zinc-300 py-2 pl-10 pr-3.5 text-sm"
          />
        </div>
        <Select
          value={sportFilter}
          onChange={(e) => setSportFilter(e.target.value)}
          className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Sports</option>
          {sports.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
        <div className="grid grid-cols-1 gap-2 min-w-0 sm:grid-cols-2">
          {defaultType === "ALL" ? (
            <Select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              aria-label="Booking type"
              className="w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-2.5 py-2 text-sm"
            >
              <option value="">All Types</option>
              <option value="INDIVIDUAL">Individual</option>
              <option value="GROUP">Group</option>
            </Select>
          ) : null}
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Booking status"
            className={`${defaultType === "ALL" ? "" : "sm:col-span-2 "}w-full min-w-0 max-w-full rounded-xl border border-zinc-300 bg-white px-2.5 py-2 text-sm`}
          >
            <option value="">All Statuses</option>
            <option value="CONFIRMED">Confirmed</option>
            <option value="PARTIALLY_STARTED">Partially Started</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="COMPLETED">Completed</option>
            <option value="CANCELLED">Cancelled</option>
          </Select>
        </div>
      </div>

      {bookingsQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading bookings...
        </div>
      ) : bookingsQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(bookingsQuery.error, "Failed to load bookings.")}
        </div>
      ) : bookings.length === 0 ? (
        <EmptyState
          icon={defaultType === "GROUP" ? UsersRound : CalendarDays}
          title="No bookings found"
          description="Create an individual or group booking for Badminton or Pickleball."
          action={
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
            >
              Create Booking
            </button>
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-4 py-3.5">Booking ID</th>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Sport</th>
                  <th className="px-4 py-3.5">Type</th>
                  <th className="px-4 py-3.5">Participants</th>
                  <th className="px-4 py-3.5">Total Player-Hours</th>
                  <th className="px-4 py-3.5">Booking Date</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Created By</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {bookings.map((booking) => (
                  <tr key={booking.id} className="hover:bg-zinc-50/70">
                    <td className="px-4 py-4 font-mono text-xs font-bold text-red-700">
                      {booking.booking_reference}
                    </td>
                    <td className="px-4 py-4">
                      <div className="font-semibold text-[#171717]">
                        {booking.primary_customer.full_name}
                      </div>
                      <div className="text-xs text-zinc-500">
                        {booking.primary_customer.mobile_number}
                      </div>
                    </td>
                    <td className="px-4 py-4 font-medium text-zinc-700">{booking.sport.name}</td>
                    <td className="px-4 py-4">
                      <StatusBadge
                        label={booking.booking_type}
                        tone={booking.booking_type === "GROUP" ? "indigo" : "slate"}
                      />
                    </td>
                    <td className="px-4 py-4 text-zinc-700">{booking.total_participants}</td>
                    <td className="px-4 py-4">
                      <div className="font-semibold text-[#171717]">
                        {formatMinutesAsHours(booking.total_allocated_minutes)}
                      </div>
                      <div className="text-xs text-zinc-500">
                        {formatCurrency(booking.total_amount)} &middot;{" "}
                        <span
                          className={`font-semibold ${
                            booking.payment_status === "PAID"
                              ? "text-emerald-700"
                              : booking.payment_status === "PARTIALLY_PAID"
                                ? "text-[#E52424]"
                                : "text-amber-700"
                          }`}
                        >
                          {booking.payment_status}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-4 text-xs text-[#525252]">
                      {formatDate(booking.booking_date)}
                    </td>
                    <td className="px-4 py-4">
                      <StatusBadge
                        label={booking.booking_status}
                        tone={
                          booking.booking_status === "CANCELLED"
                            ? "danger"
                            : booking.booking_status === "COMPLETED"
                              ? "success"
                              : "indigo"
                        }
                      />
                    </td>
                    <td className="px-4 py-4 text-xs text-zinc-500">
                      {booking.created_by_name || "Staff"}
                    </td>
                    <td className="px-4 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => setDetailBookingId(booking.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E5E7EB] px-2.5 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <BookingCreateModal
        open={createOpen}
        initialType={defaultType === "GROUP" ? "GROUP" : "INDIVIDUAL"}
        onClose={() => setCreateOpen(false)}
        onCreated={(created) => {
          setCreateOpen(false);
          setDetailBookingId(created.id);
        }}
      />

      <BookingDetailModal
        bookingId={detailBookingId}
        onClose={() => setDetailBookingId(null)}
      />
    </div>
  );
}
