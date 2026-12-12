import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Award,
  Banknote,
  CalendarRange,
  Clock,
  IndianRupee,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { billingService } from "../../services/billingService";
import { facilityService } from "../../services/facilityService";
import type { RevenuePeriod } from "../../types/billing";
import { extractApiError, formatCurrency } from "../../utils/format";
import { Select } from "../../components/ui/Select";

const CHART_COLORS = ["#E52424", "#171717", "#10b981", "#f59e0b"];

const PERIOD_PRESETS: Array<{ value: RevenuePeriod; label: string }> = [
  { value: "today", label: "Today" },
  { value: "week", label: "This Week" },
  { value: "month", label: "This Month" },
  { value: "all", label: "All Time" },
  { value: "custom", label: "Custom" },
];

export function RevenueSummaryPage() {
  const [period, setPeriod] = useState<RevenuePeriod>("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sportId, setSportId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("");
  const [paymentStatus, setPaymentStatus] = useState("");
  const [chartView, setChartView] = useState<"category" | "method">("category");

  const sportsQuery = useQuery({
    queryKey: ["sports", "revenue-reports"],
    queryFn: () => facilityService.listSports(),
  });

  const revenueQuery = useQuery({
    queryKey: ["revenue-report", period, dateFrom, dateTo, sportId, paymentMethod, paymentStatus],
    queryFn: () =>
      billingService.getRevenueReport({
        period: period === "custom" ? undefined : period,
        date_from: period === "custom" ? dateFrom || undefined : undefined,
        date_to: period === "custom" ? dateTo || undefined : undefined,
        sport_id: sportId || undefined,
        payment_method: paymentMethod || undefined,
        payment_status: paymentStatus || undefined,
      }),
  });

  const membershipSummaryQuery = useQuery({
    queryKey: ["membership-summary", sportId],
    queryFn: () => billingService.getMembershipSummary(sportId || undefined),
  });

  const revenue = revenueQuery.data;
  const msSummary = membershipSummaryQuery.data;

  const dailyData = (revenue?.daily_series ?? []).map((item) => ({
    date: item.date,
    Cash: Number(item.cash_amount),
    UPI: Number(item.upi_amount),
    Membership: Number(item.membership_amount),
    Booking: Number(item.booking_amount),
    Total: Number(item.total_amount),
  }));

  const sportPieData = (revenue?.by_sport ?? []).map((item) => ({
    name: item.sport_name,
    value: Number(item.total_amount),
    count: item.transaction_count,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Revenue &amp; Billing Reports</h2>
          <p className="text-sm text-zinc-500">
            Separated Membership &amp; Normal Booking revenue, Cash vs UPI breakdown, pending
            balances, and sport analytics.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            revenueQuery.refetch();
            membershipSummaryQuery.refetch();
          }}
          className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh Reports
        </button>
      </div>

      {/* Period Presets & Filters */}
      <div className="space-y-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            {PERIOD_PRESETS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  setPeriod(opt.value);
                  if (opt.value !== "custom") {
                    setDateFrom("");
                    setDateTo("");
                  }
                }}
                className={`inline-flex h-8 items-center gap-1 rounded-lg px-3 text-xs font-semibold transition-colors ${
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
          {revenue?.period_start || revenue?.period_end ? (
            <span className="text-xs font-medium text-zinc-500">
              Showing: {revenue.period_start ?? "..."} to {revenue.period_end ?? "..."}
            </span>
          ) : (
            <span className="text-xs font-medium text-zinc-500">Showing: All recorded dates</span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="block text-[11px] font-semibold uppercase text-zinc-500">From</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setPeriod("custom");
                setDateFrom(e.target.value);
              }}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-zinc-500">To</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setPeriod("custom");
                setDateTo(e.target.value);
              }}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-zinc-500">Sport</label>
            <Select
              value={sportId}
              onChange={(e) => setSportId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All Sports</option>
              {(sportsQuery.data ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-zinc-500">
              Method
            </label>
            <Select
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">Cash + UPI</option>
              <option value="CASH">Cash Only</option>
              <option value="UPI_GPAY">UPI / GPay Only</option>
            </Select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold uppercase text-zinc-500">
              Status
            </label>
            <Select
              value={paymentStatus}
              onChange={(e) => setPaymentStatus(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">Settled + Refunded</option>
              <option value="PAID">PAID</option>
              <option value="PENDING">PENDING</option>
              <option value="REFUNDED">REFUNDED</option>
            </Select>
          </div>
        </div>
      </div>

      {revenueQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {extractApiError(revenueQuery.error, "Unable to load revenue analytics.")}
        </div>
      ) : null}

      {/* Top Financial KPIs: 4 Separated Revenue Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#171717] bg-[#171717] p-5 text-white shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-zinc-300">
              Total Revenue
            </span>
            <div className="rounded-lg bg-[#E52424] p-1.5 text-white">
              <IndianRupee className="h-4 w-4" />
            </div>
          </div>
          <p className="mt-2 text-2xl font-extrabold">
            {formatCurrency(revenue?.total_revenue ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-300">
            Cash {formatCurrency(revenue?.cash_revenue ?? 0)} &bull; UPI{" "}
            {formatCurrency(revenue?.upi_revenue ?? 0)}
          </p>
          <p className="mt-0.5 text-[11px] text-zinc-400">
            Excludes pending &amp; unverified UPI
          </p>
        </div>

        <div className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-zinc-500">
              Membership Revenue
            </span>
            <Award className="h-5 w-5 text-[#E52424]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#171717]">
            {formatCurrency(revenue?.membership_revenue ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-600">
            Cash {formatCurrency(revenue?.membership_cash_revenue ?? 0)} &bull; UPI{" "}
            {formatCurrency(revenue?.membership_upi_revenue ?? 0)}
          </p>
          <p className="mt-0.5 text-[11px] text-zinc-500">
            {revenue?.membership_transaction_count ?? 0} settled purchase/renewal(s)
          </p>
        </div>

        <div className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-zinc-500">
              Normal Booking Revenue
            </span>
            <Banknote className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#171717]">
            {formatCurrency(revenue?.booking_session_revenue ?? 0)}
          </p>
          <p className="mt-1 text-xs text-zinc-600">
            Cash {formatCurrency(revenue?.booking_cash_revenue ?? 0)} &bull; UPI{" "}
            {formatCurrency(revenue?.booking_upi_revenue ?? 0)}
          </p>
          <p className="mt-0.5 text-[11px] text-zinc-500">
            Bookings {formatCurrency(revenue?.booking_payment_revenue ?? 0)} + Extra/OT{" "}
            {formatCurrency(revenue?.session_overtime_revenue ?? 0)}
          </p>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase text-amber-800">
              Pending Payments
            </span>
            <Clock className="h-5 w-5 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-900">
            {formatCurrency(revenue?.pending_payments_amount ?? 0)}
          </p>
          <p className="mt-1 text-xs text-amber-800">
            UPI Pending: {formatCurrency(revenue?.pending_upi_amount ?? 0)} (
            {revenue?.pending_upi_count ?? 0}) &bull; Booking Bal:{" "}
            {formatCurrency(revenue?.outstanding_booking_amount ?? 0)} &bull; Extra/OT:{" "}
            {formatCurrency(revenue?.unpaid_additional_charges_amount ?? 0)}
          </p>
          <p className="mt-0.5 flex items-center gap-1 text-[11px] text-amber-700">
            <RotateCcw className="h-3 w-3" />
            Excluded from revenue &middot; Refunded:{" "}
            {formatCurrency(revenue?.refunded_total ?? 0)}
          </p>
        </div>
      </div>

      {/* Membership Health Row */}
      <div className="grid grid-cols-2 gap-4 rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm sm:grid-cols-5">
        <div>
          <p className="text-xs font-semibold uppercase text-zinc-500">Active Memberships</p>
          <p className="mt-1 text-xl font-bold text-emerald-700">{msSummary?.active_count ?? 0}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase text-zinc-500">Expiring (7 Days)</p>
          <p className="mt-1 text-xl font-bold text-amber-600">
            {msSummary?.expiring_soon_count ?? 0}
          </p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase text-zinc-500">Exhausted Wallets</p>
          <p className="mt-1 text-xl font-bold text-zinc-700">
            {msSummary?.exhausted_count ?? 0}
          </p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase text-zinc-500">Pending Payment</p>
          <p className="mt-1 text-xl font-bold text-rose-600">
            {msSummary?.pending_payment_count ?? 0}
          </p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase text-zinc-500">Membership Revenue</p>
          <p className="mt-1 text-xl font-bold text-red-700">
            {formatCurrency(revenue?.membership_revenue ?? msSummary?.total_membership_revenue ?? 0)}
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-[#171717]">
                Daily Revenue Trend (
                {chartView === "category" ? "Membership vs Booking" : "Cash vs UPI"})
              </h3>
              <p className="text-xs text-zinc-500">
                Verified settled payments grouped by IST collection date
              </p>
            </div>
            <div className="inline-flex rounded-lg border border-[#E5E7EB] bg-zinc-50 p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => setChartView("category")}
                className={`rounded-md px-2.5 py-1 ${
                  chartView === "category"
                    ? "bg-white text-[#171717] shadow-sm"
                    : "text-zinc-500"
                }`}
              >
                Membership vs Booking
              </button>
              <button
                type="button"
                onClick={() => setChartView("method")}
                className={`rounded-md px-2.5 py-1 ${
                  chartView === "method" ? "bg-white text-[#171717] shadow-sm" : "text-zinc-500"
                }`}
              >
                Cash vs UPI
              </button>
            </div>
          </div>
          {dailyData.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-sm text-zinc-400">
              No settled collection records in selected range.
            </div>
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dailyData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip
                    formatter={(val: number) => formatCurrency(val)}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #E5E7EB",
                      backgroundColor: "#FFFFFF",
                      fontSize: "12px",
                      color: "#171717",
                    }}
                  />
                  <Legend />
                  {chartView === "category" ? (
                    <>
                      <Bar
                        dataKey="Membership"
                        stackId="rev"
                        fill="#E52424"
                        radius={[0, 0, 0, 0]}
                      />
                      <Bar
                        dataKey="Booking"
                        stackId="rev"
                        fill="#171717"
                        radius={[4, 4, 0, 0]}
                      />
                    </>
                  ) : (
                    <>
                      <Bar dataKey="Cash" stackId="rev" fill="#171717" radius={[0, 0, 0, 0]} />
                      <Bar dataKey="UPI" stackId="rev" fill="#E52424" radius={[4, 4, 0, 0]} />
                    </>
                  )}
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-[#E5E7EB] bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-[#171717]">Sport-wise Revenue Share</h3>
          <p className="mb-4 text-xs text-zinc-500">Badminton, Pickleball &amp; General Counter</p>
          {sportPieData.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-sm text-zinc-400">
              No sport breakdown available yet.
            </div>
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={sportPieData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={88}
                    label={({ name }) => name}
                  >
                    {sportPieData.map((entry, idx) => (
                      <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val: number) => formatCurrency(val)}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #E5E7EB",
                      backgroundColor: "#FFFFFF",
                      fontSize: "12px",
                      color: "#171717",
                    }}
                  />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
