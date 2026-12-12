import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  Award,
  Building2,
  CalendarPlus,
  CreditCard,
  Eye,
  Fingerprint,
  LogIn,
  LogOut,
  PauseCircle,
  PlayCircle,
  UserPlus,
  UsersRound,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import { Card } from "../../components/ui/Card";
import { SearchInput } from "../../components/ui/SearchInput";
import { useToast } from "../../context/ToastContext";
import { BookingCreateModal } from "../../features/bookings/BookingCreateModal";
import { BookingDetailModal } from "../../features/bookings/BookingDetailModal";
import { CustomerDetailDrawer } from "../../features/customers/CustomerDetailDrawer";
import { CustomerFormModal } from "../../features/customers/CustomerFormModal";
import { CheckInModal } from "../../features/sessions/CheckInModal";
import { CheckOutModal } from "../../features/sessions/CheckOutModal";
import { useAuth } from "../../hooks/useAuth";
import { authService } from "../../services/authService";
import { billingService } from "../../services/billingService";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { sessionService } from "../../services/sessionService";
import type { BookingType } from "../../types/facility";
import type { PlayingSession, VerificationMode } from "../../types/session";
import {
  computeLiveTimer,
  extractApiError,
  formatCurrency,
  formatDate,
  formatDurationDisplay,
  formatHMS,
} from "../../utils/format";

export function StaffDashboardPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [customerLookup, setCustomerLookup] = useState("");
  const [detailCustomerId, setDetailCustomerId] = useState<string | null>(null);
  const [detailBookingId, setDetailBookingId] = useState<string | null>(null);

  const [bookingModalType, setBookingModalType] = useState<BookingType | null>(null);
  const [customerModalOpen, setCustomerModalOpen] = useState(false);
  const [checkInModalOpen, setCheckInModalOpen] = useState(false);
  const [checkInMode, setCheckInMode] = useState<VerificationMode>("BIOMETRIC");
  const [checkOutSession, setCheckOutSession] = useState<PlayingSession | null>(null);
  const [checkOutMode, setCheckOutMode] = useState<VerificationMode>("BIOMETRIC");
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const healthQuery = useQuery({
    queryKey: ["system-health"],
    queryFn: authService.checkHealth,
  });

  const customerSearchQuery = useQuery({
    queryKey: ["customers", "staff-quick-lookup", customerLookup],
    queryFn: () => customerService.listCustomers({ search: customerLookup.trim() }),
    enabled: customerLookup.trim().length >= 2,
  });

  const today = new Date().toISOString().slice(0, 10);
  const bookingsQuery = useQuery({
    queryKey: ["bookings", "staff-today", today],
    queryFn: () => bookingService.listBookings({ date_from: today, date_to: today }),
  });

  const occupancyQuery = useQuery({
    queryKey: ["facility-occupancy"],
    queryFn: sessionService.getFacilityOccupancy,
    refetchInterval: 5000,
  });

  const paymentSummaryQuery = useQuery({
    queryKey: ["payment-summary", "staff-dashboard"],
    queryFn: () => billingService.getPaymentSummary(),
  });

  const activeSessionsQuery = useQuery({
    queryKey: ["sessions", "active", "staff-dashboard"],
    queryFn: sessionService.getActiveSessions,
    refetchInterval: 5000,
  });

  const pauseMutation = useMutation({
    mutationFn: (sessionId: string) => sessionService.pauseSession(sessionId, "Paused at desk"),
    onSuccess: (s) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      showToast(`Paused ${s.customer_name}'s timer.`, "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const resumeMutation = useMutation({
    mutationFn: (sessionId: string) => sessionService.resumeSession(sessionId, "Resumed at desk"),
    onSuccess: (s) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      showToast(`Resumed ${s.customer_name}'s timer.`, "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const todaysBookings = bookingsQuery.data ?? [];
  const occ = occupancyQuery.data;
  const paySummary = paymentSummaryQuery.data;
  const activeSessions = activeSessionsQuery.data?.sessions ?? [];
  const fetchedAtMs = activeSessionsQuery.dataUpdatedAt || Date.now();
  const quickCustomers = customerSearchQuery.data ?? [];

  return (
    <div className="space-y-5 min-w-0">
      {/* Clean Light SaaS Operational Desk Bar */}
      <Card className="shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#E52424]">
                Front Desk Station
              </span>
              <StatusBadge
                label={healthQuery.data?.status === "ok" ? "Online" : "Checking"}
                tone={healthQuery.data?.status === "ok" ? "success" : "amber"}
              />
            </div>
            <h1 className="mt-1 text-xl font-bold tracking-tight text-[#171717]">
              Quick Check-In &amp; Counter Desk
            </h1>
            <p className="mt-0.5 text-xs text-[#525252] sm:text-sm">
              Operator: <strong className="text-[#171717]">{user?.full_name}</strong> &middot;{" "}
              {occ?.total_active_players ?? 0} inside &middot; {todaysBookings.length} bookings today
              &middot; {paySummary?.pending_count ?? 0} pending payments
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                setCheckInMode("BIOMETRIC");
                setCheckInModalOpen(true);
              }}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#E52424] px-3.5 text-xs font-semibold text-white transition hover:bg-red-700"
            >
              <Fingerprint className="h-4 w-4" />
              Biometric Check-In
            </button>
            <button
              type="button"
              onClick={() => {
                setCheckInMode("MANUAL_STAFF");
                setCheckInModalOpen(true);
              }}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 text-xs font-semibold text-zinc-800 transition hover:bg-zinc-50"
            >
              <LogIn className="h-4 w-4" />
              Manual Check-In
            </button>
          </div>
        </div>

        {/* Quick Customer Lookup & Creation Actions */}
        <div className="mt-4 border-t border-zinc-100 pt-4">
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
            <div className="flex-1">
              <SearchInput
                value={customerLookup}
                onChange={setCustomerLookup}
                placeholder="Quick player lookup: name, mobile, or CUST ID..."
                ariaLabel="Quick player lookup"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setBookingModalType("INDIVIDUAL")}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
              >
                <CalendarPlus className="h-3.5 w-3.5 text-[#E52424]" />
                Individual Booking
              </button>
              <button
                type="button"
                onClick={() => setBookingModalType("GROUP")}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
              >
                <UsersRound className="h-3.5 w-3.5 text-[#E52424]" />
                Group Booking
              </button>
              <button
                type="button"
                onClick={() => setCustomerModalOpen(true)}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-zinc-900 px-3 text-xs font-semibold text-white hover:bg-zinc-800"
              >
                <UserPlus className="h-3.5 w-3.5" />
                New Player
              </button>
            </div>
          </div>

          {/* Search Matches */}
          {customerLookup.trim().length >= 2 ? (
            <div className="mt-3 rounded-lg border border-[#E5E7EB] bg-zinc-50 p-3">
              {customerSearchQuery.isLoading ? (
                <p className="text-xs text-[#525252]">Searching player profiles...</p>
              ) : quickCustomers.length === 0 ? (
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#525252]">
                  <span>No player matched "{customerLookup}".</span>
                  <button
                    type="button"
                    onClick={() => setCustomerModalOpen(true)}
                    className="font-semibold text-[#E52424] hover:underline"
                  >
                    + Register New Player
                  </button>
                </div>
              ) : (
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {quickCustomers.slice(0, 6).map((c) => (
                    <div
                      key={c.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-semibold text-[#171717]">{c.full_name}</p>
                        <p className="truncate text-[#525252]">
                          {c.mobile_number} &middot; {c.customer_code}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setDetailCustomerId(c.id)}
                        className="inline-flex h-7 shrink-0 items-center gap-1 rounded-md bg-zinc-900 px-2.5 text-[11px] font-semibold text-white hover:bg-[#E52424]"
                      >
                        <Eye className="h-3 w-3" />
                        Profile
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : null}
        </div>
      </Card>

      {/* Live Sport Capacity Bars + Counter Shortcuts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-8">
          {(occ?.sports ?? []).map((sport) => (
            <Card key={sport.sport_id} padding="sm" className="shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-[#E52424]" />
                  <span className="text-sm font-bold text-[#171717]">{sport.sport_name}</span>
                </div>
                <StatusBadge
                  label={`${sport.current_occupancy} / ${sport.max_players} (${sport.available_capacity} open)`}
                  tone={sport.available_capacity === 0 ? "danger" : "success"}
                />
              </div>
              <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-zinc-100">
                <div
                  className={`h-full rounded-full transition-all ${
                    sport.available_capacity === 0 ? "bg-[#E52424]" : "bg-zinc-900"
                  }`}
                  style={{ width: `${Math.min(100, sport.utilization_pct)}%` }}
                />
              </div>
              <p className="mt-2 text-xs text-[#525252]">
                Active: {sport.active_count} &middot; Paused: {sport.paused_count} &middot;
                Overtime: {sport.overtime_count}
              </p>
            </Card>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-3 lg:col-span-4 lg:grid-cols-1">
          <Link
            to="/staff/payments"
            className="flex items-center justify-between rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm transition hover:border-zinc-300"
          >
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                Counter Payments
              </p>
              <p className="mt-0.5 text-base font-bold text-[#171717]">
                {formatCurrency(paySummary?.todays_collection ?? 0)}
              </p>
              <p className="text-xs text-amber-700">
                {paySummary?.pending_count ?? 0} awaiting verification
              </p>
            </div>
            <CreditCard className="h-5 w-5 text-[#E52424]" />
          </Link>

          <Link
            to="/staff/customer-memberships"
            className="flex items-center justify-between rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm transition hover:border-zinc-300"
          >
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                Memberships
              </p>
              <p className="mt-0.5 text-sm font-bold text-[#171717]">Assign &amp; Hours Check</p>
              <p className="text-xs text-[#525252]">Sport-isolated balances</p>
            </div>
            <Award className="h-5 w-5 text-emerald-600" />
          </Link>
        </div>
      </div>

      {/* Live Playing Timers & Check-Out Queue */}
      <Card padding="sm" className="shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-[#171717]">
              <Activity className="h-4 w-4 text-[#E52424]" />
              Active &amp; Paused Sessions ({activeSessions.length})
            </h2>
            <p className="text-xs text-[#525252]">
              Pause, resume, or complete check-out via biometric verification or manual fallback.
            </p>
          </div>
          <Link
            to="/staff/active-sessions"
            className="text-xs font-semibold text-[#E52424] hover:underline"
          >
            Open Session Console
          </Link>
        </div>

        <div className="mt-3.5">
          {activeSessions.length === 0 ? (
            <p className="rounded-lg border border-dashed border-[#E5E7EB] p-6 text-center text-xs text-[#525252]">
              No active or paused player sessions right now.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {activeSessions.map((s) => {
                const live = computeLiveTimer(s, nowMs, fetchedAtMs);
                return (
                  <div
                    key={s.id}
                    className={`flex flex-col justify-between gap-3 rounded-xl border p-3.5 ${
                      live.isOvertime
                        ? "border-red-300 bg-red-50/40"
                        : "border-[#E5E7EB] bg-zinc-50/60"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold text-[#171717]">
                          {s.customer_name}
                        </p>
                        <p className="text-xs text-[#525252]">
                          {s.sport_name} &middot; {s.session_code}
                          {s.is_membership_session
                            ? ` · ${s.membership_plan_name || "Membership"}`
                            : ""}
                        </p>
                      </div>
                      <StatusBadge
                        label={s.session_status}
                        tone={
                          s.session_status === "PAUSED"
                            ? "amber"
                            : live.isOvertime
                            ? "danger"
                            : "success"
                        }
                      />
                    </div>

                    <div className="flex items-center justify-between rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs">
                      <span className="text-[#525252]">
                        Elapsed:{" "}
                        <strong className="font-mono text-[#171717]">
                          {formatHMS(live.elapsedSeconds)}
                        </strong>
                      </span>
                      <span
                        className={`font-mono font-bold ${
                          live.isOvertime ? "text-[#E52424]" : "text-emerald-700"
                        }`}
                      >
                        {live.isOvertime
                          ? `+${formatHMS(live.overtimeSeconds)} OT`
                          : s.session_mode === "MEMBERSHIP_OPEN"
                            ? `${formatDurationDisplay(live.remainingSeconds)} wallet left`
                            : `${formatHMS(live.remainingSeconds)} left`}
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      {s.session_status === "PAUSED" ? (
                        <button
                          type="button"
                          disabled={resumeMutation.isPending}
                          onClick={() => resumeMutation.mutate(s.id)}
                          className="inline-flex h-8 items-center gap-1 rounded-lg bg-emerald-600 px-2.5 text-xs font-semibold text-white hover:bg-emerald-700"
                        >
                          <PlayCircle className="h-3.5 w-3.5" />
                          Resume
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={pauseMutation.isPending}
                          onClick={() => pauseMutation.mutate(s.id)}
                          className="inline-flex h-8 items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-2.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                        >
                          <PauseCircle className="h-3.5 w-3.5" />
                          Pause
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setCheckOutMode("BIOMETRIC");
                          setCheckOutSession(s);
                        }}
                        className="inline-flex h-8 items-center gap-1 rounded-lg bg-[#E52424] px-2.5 text-xs font-semibold text-white hover:bg-red-700"
                      >
                        <Fingerprint className="h-3.5 w-3.5" />
                        Bio Out
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setCheckOutMode("MANUAL_STAFF");
                          setCheckOutSession(s);
                        }}
                        className="inline-flex h-8 items-center gap-1 rounded-lg border border-zinc-300 bg-white px-2.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-100"
                      >
                        <LogOut className="h-3.5 w-3.5" />
                        Manual Out
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </Card>

      {/* Today's Bookings Queue */}
      <Card padding="sm" className="shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-[#171717]">
            Today&apos;s Bookings ({formatDate(today)})
          </h2>
          <Link to="/staff/bookings" className="text-xs font-semibold text-[#E52424] hover:underline">
            All Bookings
          </Link>
        </div>

        {bookingsQuery.isLoading ? (
          <p className="mt-4 text-sm text-[#525252]">Loading today&apos;s bookings...</p>
        ) : todaysBookings.length === 0 ? (
          <p className="mt-4 rounded-lg border border-dashed border-[#E5E7EB] p-6 text-center text-xs text-[#525252]">
            No bookings created for today ({formatDate(today)}) yet.
          </p>
        ) : (
          <div className="mt-3 divide-y divide-zinc-100">
            {todaysBookings.slice(0, 8).map((b) => (
              <div
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-3 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-[#171717]">
                    {b.booking_reference} &middot; {b.primary_customer.full_name}
                  </p>
                  <p className="text-xs text-[#525252]">
                    {b.sport.name} &middot; {b.booking_type} &middot; {b.total_participants}{" "}
                    player(s)
                  </p>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <div className="text-right">
                    <StatusBadge label={b.booking_status} tone="indigo" />
                    <p className="mt-1 text-xs font-bold text-zinc-800">
                      {formatCurrency(b.total_amount)}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setDetailBookingId(b.id)}
                    className="inline-flex h-8 items-center rounded-lg border border-zinc-300 bg-white px-2.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                  >
                    Details
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <CustomerDetailDrawer
        customerId={detailCustomerId}
        onClose={() => setDetailCustomerId(null)}
      />

      <BookingDetailModal
        bookingId={detailBookingId}
        onClose={() => setDetailBookingId(null)}
      />

      <BookingCreateModal
        open={Boolean(bookingModalType)}
        initialType={bookingModalType ?? "INDIVIDUAL"}
        onClose={() => setBookingModalType(null)}
        onCreated={() => {
          setBookingModalType(null);
          queryClient.invalidateQueries({ queryKey: ["bookings"] });
        }}
      />

      <CustomerFormModal
        open={customerModalOpen}
        editingCustomer={null}
        onClose={() => setCustomerModalOpen(false)}
        onSaved={(saved, reused) => {
          queryClient.invalidateQueries({ queryKey: ["customers"] });
          showToast(
            reused
              ? `Reused existing customer ${saved.full_name}.`
              : `Registered ${saved.full_name}.`,
           "success"
          );
          setCustomerModalOpen(false);
        }}
      />

      <CheckInModal
        open={checkInModalOpen}
        initialMode={checkInMode}
        onClose={() => setCheckInModalOpen(false)}
      />

      <CheckOutModal
        session={checkOutSession}
        initialMode={checkOutMode}
        onClose={() => setCheckOutSession(null)}
      />
    </div>
  );
}
