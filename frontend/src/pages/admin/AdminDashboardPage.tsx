import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Award,
  Banknote,
  Building2,
  CalendarDays,
  CalendarRange,
  Clock,
  Fingerprint,
  Globe,
  IndianRupee,
  LogIn,
  ShieldCheck,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatusBadge } from "../../components/StatusBadge";
import { Card } from "../../components/ui/Card";
import { PageHeader } from "../../components/ui/PageHeader";
import { StatCard } from "../../components/ui/StatCard";
import { useAuth } from "../../hooks/useAuth";
import { authService } from "../../services/authService";
import { billingService } from "../../services/billingService";
import { biometricService } from "../../services/biometricService";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { publicService } from "../../services/publicService";
import { sessionService } from "../../services/sessionService";
import { userService } from "../../services/userService";
import type { RevenuePeriod } from "../../types/billing";
import { formatCurrency, formatHMS, formatTimeIST } from "../../utils/format";

const PERIOD_OPTIONS: Array<{ value: RevenuePeriod; label: string }> = [
  { value: "today", label: "Today" },
  { value: "week", label: "This Week" },
  { value: "month", label: "This Month" },
  { value: "all", label: "All Time" },
  { value: "custom", label: "Custom" },
];

export function AdminDashboardPage() {
  const { user } = useAuth();
  const [period, setPeriod] = useState<RevenuePeriod>("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [trendMode, setTrendMode] = useState<"category" | "method">("category");

  const healthQuery = useQuery({
    queryKey: ["system-health"],
    queryFn: authService.checkHealth,
  });

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => userService.listUsers(),
  });

  const customersQuery = useQuery({
    queryKey: ["customers", "dashboard"],
    queryFn: () => customerService.listCustomers(),
  });

  const bookingsQuery = useQuery({
    queryKey: ["bookings", "dashboard"],
    queryFn: () => bookingService.listBookings(),
  });

  const occupancyQuery = useQuery({
    queryKey: ["facility-occupancy"],
    queryFn: sessionService.getFacilityOccupancy,
    refetchInterval: 5000,
  });

  const membershipSummaryQuery = useQuery({
    queryKey: ["membership-summary", "dashboard"],
    queryFn: () => billingService.getMembershipSummary(),
  });

  const revenueReportQuery = useQuery({
    queryKey: ["revenue-report", "dashboard", period, dateFrom, dateTo],
    queryFn: () =>
      billingService.getRevenueReport(
        period === "custom"
          ? {
              date_from: dateFrom || undefined,
              date_to: dateTo || undefined,
            }
          : { period }
      ),
    refetchInterval: 15000,
  });

  const devicesQuery = useQuery({
    queryKey: ["biometric-devices", "dashboard"],
    queryFn: () => biometricService.listDevices(false),
  });

  const enquiriesQuery = useQuery({
    queryKey: ["website", "enquiries", "NEW"],
    queryFn: () => publicService.listEnquiries("NEW"),
  });

  const occ = occupancyQuery.data;
  const msSummary = membershipSummaryQuery.data;
  const revReport = revenueReportQuery.data;
  const devices = devicesQuery.data ?? [];
  const disconnectedDevices = devices.filter((d) => d.status !== "ONLINE" && d.is_active);
  const newEnquiries = enquiriesQuery.data ?? [];

  const chartData = (revReport?.daily_series ?? []).slice(-14).map((d) => ({
    date: d.date.slice(5),
    Cash: Number(d.cash_amount || 0),
    UPI: Number(d.upi_amount || 0),
    Membership: Number(d.membership_amount || 0),
    Booking: Number(d.booking_amount || 0),
    Total: Number(d.total_amount || 0),
  }));

  return (
    <div className="space-y-6 min-w-0">
      <PageHeader
        eyebrow="Enterprise Overview"
        title="Arena Command Center"
        description={`Signed in as ${user?.full_name}. Real-time facility capacity, revenue tracking, memberships, and hardware status.`}
        actions={
          <>
            <Link
              to="/admin/website"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <Globe className="h-4 w-4 text-[#E52424]" />
              Website CMS
            </Link>
            <Link
              to="/admin/active-sessions"
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#E52424] px-3.5 text-xs font-semibold text-white hover:bg-red-700"
            >
              <LogIn className="h-4 w-4" />
              Live Sessions
            </Link>
          </>
        }
      />

      {/* 1. Business & Revenue Overview (4 Separated Cards + Date Presets) */}
      <section aria-label="Business Overview" className="space-y-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xs font-bold uppercase tracking-widest text-zinc-500">
              1. Business &amp; Revenue Overview
            </h2>
            <StatusBadge
              label={healthQuery.data?.status === "ok" ? "System Online" : "Checking API"}
              tone={healthQuery.data?.status === "ok" ? "success" : "amber"}
            />
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {PERIOD_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setPeriod(opt.value)}
                className={`inline-flex h-8 items-center gap-1 rounded-lg px-2.5 text-xs font-semibold transition-colors ${
                  period === opt.value
                    ? "bg-[#E52424] text-white shadow-sm"
                    : "border border-[#E5E7EB] bg-white text-[#525252] hover:bg-zinc-50"
                }`}
              >
                {opt.value === "custom" ? <CalendarRange className="h-3.5 w-3.5" /> : null}
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {period === "custom" ? (
          <div className="flex flex-wrap items-end gap-3 rounded-xl border border-[#E5E7EB] bg-white p-3 shadow-sm">
            <div className="min-w-[140px] flex-1 sm:flex-initial">
              <label className="block text-[11px] font-semibold uppercase text-zinc-500">
                From Date
              </label>
              <input
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-zinc-300 px-2.5 text-xs"
              />
            </div>
            <div className="min-w-[140px] flex-1 sm:flex-initial">
              <label className="block text-[11px] font-semibold uppercase text-zinc-500">
                To Date
              </label>
              <input
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-zinc-300 px-2.5 text-xs"
              />
            </div>
            <button
              type="button"
              onClick={() => {
                setDateFrom("");
                setDateTo("");
              }}
              className="h-9 rounded-lg border border-zinc-300 px-3 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
            >
              Clear Dates
            </button>
          </div>
        ) : null}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {/* Card 1: Total Revenue (Visually Prominent) */}
          <Link
            to="/admin/reports"
            className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E52424]"
          >
            <div className="flex h-full flex-col justify-between rounded-xl border border-[#171717] bg-[#171717] p-4 text-white shadow-sm transition-colors hover:border-[#E52424]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-300">
                  Total Revenue
                </span>
                <div className="shrink-0 rounded-lg bg-[#E52424] p-1.5 text-white">
                  <IndianRupee className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-2.5 flex items-baseline justify-between gap-2">
                <span className="text-2xl font-extrabold tracking-tight text-white">
                  {formatCurrency(revReport?.total_revenue ?? 0)}
                </span>
                <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                  Settled Only
                </span>
              </div>
              <div className="mt-2 space-y-0.5 text-xs text-zinc-300">
                <p>
                  Cash {formatCurrency(revReport?.cash_revenue ?? 0)} &bull; UPI{" "}
                  {formatCurrency(revReport?.upi_revenue ?? 0)}
                </p>
                <p className="text-[11px] text-zinc-400">
                  Membership + Normal Booking settled
                </p>
              </div>
            </div>
          </Link>

          {/* Card 2: Membership Revenue */}
          <StatCard
            label="Membership Revenue"
            value={formatCurrency(revReport?.membership_revenue ?? 0)}
            hint={`Cash ${formatCurrency(revReport?.membership_cash_revenue ?? 0)} • UPI ${formatCurrency(
              revReport?.membership_upi_revenue ?? 0
            )} • ${revReport?.membership_transaction_count ?? 0} settled (${msSummary?.active_count ?? 0} active)`}
            icon={Award}
            tone="crimson"
            to="/admin/customer-memberships"
          />

          {/* Card 3: Normal Booking Revenue */}
          <StatCard
            label="Normal Booking Revenue"
            value={formatCurrency(revReport?.booking_session_revenue ?? 0)}
            hint={`Cash ${formatCurrency(revReport?.booking_cash_revenue ?? 0)} • UPI ${formatCurrency(
              revReport?.booking_upi_revenue ?? 0
            )} • Bookings ${formatCurrency(
              revReport?.booking_payment_revenue ?? 0
            )} + Extra/OT ${formatCurrency(revReport?.session_overtime_revenue ?? 0)}`}
            icon={Banknote}
            tone="emerald"
            to="/admin/bookings"
          />

          {/* Card 4: Pending Payments */}
          <StatCard
            label="Pending Payments"
            value={formatCurrency(revReport?.pending_payments_amount ?? 0)}
            hint={`UPI Unverified: ${formatCurrency(revReport?.pending_upi_amount ?? 0)} (${
              revReport?.pending_upi_count ?? 0
            }) • Booking Bal: ${formatCurrency(
              revReport?.outstanding_booking_amount ?? 0
            )} • Extra/OT Due: ${formatCurrency(
              revReport?.unpaid_additional_charges_amount ?? 0
            )} • Excluded from revenue`}
            icon={Clock}
            tone={(revReport?.pending_payments_count ?? 0) > 0 ? "amber" : "default"}
            to="/admin/payments"
          />
        </div>
      </section>

      {/* 2. Live Facility Operations: Badminton & Pickleball Occupancy */}
      <section aria-label="Sport Occupancy" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xs font-bold uppercase tracking-widest text-zinc-500">
              2. Live Facility Occupancy (Badminton &amp; Pickleball)
            </h2>
            <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-0.5 text-[11px] font-semibold text-[#171717]">
              <Activity className="h-3 w-3 text-[#E52424]" />
              {occ?.total_active_players ?? 0} inside &bull; {occ?.total_paused_players ?? 0}{" "}
              paused &bull; {occ?.total_overtime_players ?? 0} overtime
            </span>
          </div>
          <Link
            to="/admin/capacity-settings"
            className="text-xs font-semibold text-[#E52424] hover:underline"
          >
            Adjust Capacity Rules
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {(occ?.sports ?? []).map((sport) => {
            const pct = Math.min(100, sport.utilization_pct);
            return (
              <Card key={sport.sport_id}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="rounded-lg bg-red-50 p-2.5 text-[#E52424]">
                      <Building2 className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-[#171717]">{sport.sport_name}</h3>
                      <p className="text-xs text-[#525252]">
                        {sport.current_occupancy} of {sport.max_players} max players inside
                      </p>
                    </div>
                  </div>
                  <StatusBadge
                    label={`${sport.available_capacity} slots open`}
                    tone={sport.available_capacity === 0 ? "danger" : "success"}
                  />
                </div>

                <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-zinc-100">
                  <div
                    className={`h-full rounded-full transition-all ${sport.current_occupancy >= sport.max_players
                      ? "bg-[#E52424]"
                      : pct >= 80
                        ? "bg-amber-500"
                        : "bg-[#171717]"
                      }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>

                <div className="mt-3 grid grid-cols-3 border-t border-zinc-100 pt-3 text-xs text-[#525252]">
                  <span>
                    Active: <strong className="text-[#171717]">{sport.active_count}</strong>
                  </span>
                  <span className="text-center">
                    Paused: <strong className="text-[#171717]">{sport.paused_count}</strong>
                  </span>
                  <span className="text-right">
                    Overtime:{" "}
                    <strong
                      className={sport.overtime_count > 0 ? "text-[#E52424]" : "text-[#171717]"}
                    >
                      {sport.overtime_count}
                    </strong>
                  </span>
                </div>
              </Card>
            );
          })}
        </div>
      </section>

      {/* 3. Analytics & Operational Alerts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Revenue Trend Chart (Real Data Only) */}
        <Card className="lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-[#171717]">
                Daily Revenue Trend (
                {trendMode === "category" ? "Membership vs Booking" : "Cash vs UPI"})
              </h2>
              <p className="text-xs text-zinc-500">
                Membership {formatCurrency(revReport?.membership_revenue ?? 0)} + Booking{" "}
                {formatCurrency(revReport?.booking_session_revenue ?? 0)} ={" "}
                <strong className="text-[#171717]">
                  {formatCurrency(revReport?.total_revenue ?? 0)}
                </strong>
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-lg border border-[#E5E7EB] bg-zinc-50 p-0.5 text-[11px] font-semibold">
                <button
                  type="button"
                  onClick={() => setTrendMode("category")}
                  className={`rounded-md px-2 py-1 ${
                    trendMode === "category" ? "bg-white text-[#171717] shadow-sm" : "text-zinc-500"
                  }`}
                >
                  Category
                </button>
                <button
                  type="button"
                  onClick={() => setTrendMode("method")}
                  className={`rounded-md px-2 py-1 ${
                    trendMode === "method" ? "bg-white text-[#171717] shadow-sm" : "text-zinc-500"
                  }`}
                >
                  Cash/UPI
                </button>
              </div>
              <Link to="/admin/reports" className="text-xs font-semibold text-[#E52424] hover:underline">
                Full Revenue Report
              </Link>
            </div>
          </div>

          <div className="mt-4 h-64 w-full">
            {chartData.length === 0 ? (
              <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-[#E5E7EB] text-xs text-zinc-500">
                No settled revenue records found for selected period.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#52525b" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#52525b" }} />
                  <Tooltip
                    formatter={(val: number) => formatCurrency(val)}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #e4e4e7",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  {trendMode === "category" ? (
                    <>
                      <Bar dataKey="Membership" stackId="rev" fill="#E52424" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="Booking" stackId="rev" fill="#171717" radius={[4, 4, 0, 0]} />
                    </>
                  ) : (
                    <>
                      <Bar dataKey="Cash" stackId="rev" fill="#171717" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="UPI" stackId="rev" fill="#E52424" radius={[4, 4, 0, 0]} />
                    </>
                  )}
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        {/* Overtime Monitoring & Alerts */}
        <Card className="lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-bold text-[#171717]">
              <AlertTriangle className="h-4 w-4 text-[#E52424]" />
              Overtime &amp; Operational Alerts
            </h2>
            <Link
              to="/admin/active-sessions"
              className="text-xs font-semibold text-[#E52424] hover:underline"
            >
              Manage
            </Link>
          </div>

          <div className="mt-4 space-y-2.5">
            {disconnectedDevices.length > 0 ? (
              <Link
                to="/admin/biometrics"
                className="flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900"
              >
                <span className="flex items-center gap-2 font-semibold">
                  <Fingerprint className="h-4 w-4 text-[#E52424]" />
                  {disconnectedDevices.length} biometric reader(s) offline
                </span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : null}

            {newEnquiries.length > 0 ? (
              <Link
                to="/admin/website"
                className="flex items-center justify-between rounded-lg border border-[#E5E7EB] bg-zinc-50 px-3 py-2 text-xs text-[#171717]"
              >
                <span className="font-semibold">
                  {newEnquiries.length} unread public website enquiries
                </span>
                <ArrowRight className="h-3.5 w-3.5 text-[#E52424]" />
              </Link>
            ) : null}

            {(occ?.overtime_sessions ?? []).map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs"
              >
                <span className="font-semibold text-red-900">
                  {s.customer_name} &bull; {s.sport_name}
                </span>
                <span className="font-mono font-bold text-red-700">
                  +{formatHMS(s.overtime_seconds)} OT
                </span>
              </div>
            ))}

            {(occ?.nearing_completion ?? []).map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs"
              >
                <span className="font-semibold text-amber-900">
                  {s.customer_name} &bull; {s.sport_name}
                </span>
                <span className="font-mono font-bold text-amber-800">
                  {formatHMS(s.remaining_seconds)} left
                </span>
              </div>
            ))}

            {disconnectedDevices.length === 0 &&
              newEnquiries.length === 0 &&
              (occ?.overtime_sessions.length ?? 0) === 0 &&
              (occ?.nearing_completion.length ?? 0) === 0 ? (
              <div className="rounded-lg border border-dashed border-[#E5E7EB] px-4 py-8 text-center text-xs text-zinc-500">
                No active overtime, expiring sessions, or hardware alerts.
              </div>
            ) : null}
          </div>
        </Card>
      </div>

      {/* 4. Secondary Facility Metrics & Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 lg:col-span-5 lg:grid-cols-1">
          <StatCard
            label="Total Customers"
            value={customersQuery.data?.length ?? 0}
            icon={Users}
            to="/admin/customers"
          />
          <StatCard
            label="Recorded Bookings"
            value={bookingsQuery.data?.length ?? 0}
            icon={CalendarDays}
            to="/admin/bookings"
          />
          <StatCard
            label="Active Staff & Admin Accounts"
            value={usersQuery.data?.filter((u) => u.is_active).length ?? 0}
            icon={ShieldCheck}
            to="/admin/staff"
          />
        </div>

        <Card className="lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-[#171717]">Recent Player Activity</h2>
            <Link
              to="/admin/attendance"
              className="text-xs font-semibold text-[#E52424] hover:underline"
            >
              Attendance Log
            </Link>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                Recent Check-Ins
              </p>
              <div className="mt-2 divide-y divide-zinc-100">
                {(occ?.recent_check_ins ?? []).length === 0 ? (
                  <p className="py-4 text-xs text-zinc-500">No recent check-ins</p>
                ) : (
                  occ?.recent_check_ins.slice(0, 5).map((s) => (
                    <div key={s.id} className="flex items-center justify-between py-2 text-xs">
                      <span className="truncate font-semibold text-[#171717]">
                        {s.customer_name}
                      </span>
                      <span className="shrink-0 text-[#525252]">
                        {s.sport_name} &middot; {formatTimeIST(s.check_in_at)}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                Recent Check-Outs
              </p>
              <div className="mt-2 divide-y divide-zinc-100">
                {(occ?.recent_check_outs ?? []).length === 0 ? (
                  <p className="py-4 text-xs text-zinc-500">No recent check-outs</p>
                ) : (
                  occ?.recent_check_outs.slice(0, 5).map((s) => (
                    <div key={s.id} className="flex items-center justify-between py-2 text-xs">
                      <span className="truncate font-semibold text-[#171717]">
                        {s.customer_name}
                      </span>
                      <span className="shrink-0 text-[#525252]">
                        {s.sport_name} &middot; {formatTimeIST(s.check_out_at)}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
