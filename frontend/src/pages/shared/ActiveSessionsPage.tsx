import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  Eye,
  History,
  LogIn,
  LogOut,
  PauseCircle,
  PlayCircle,
  Wrench,
} from "lucide-react";
import { sessionService } from "../../services/sessionService";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import {
  computeLiveTimer,
  extractApiError,
  formatCurrency,
  formatDurationDisplay,
  formatHMS,
  formatMinutesAsHours,
  formatTimeIST,
} from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import { CheckInModal } from "../../features/sessions/CheckInModal";
import { CheckOutModal } from "../../features/sessions/CheckOutModal";
import { ManualCorrectionModal } from "../../features/sessions/ManualCorrectionModal";
import { SessionDetailDrawer } from "../../features/sessions/SessionDetailDrawer";
import type { PlayingSession } from "../../types/session";

export function ActiveSessionsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"ACTIVE" | "HISTORY">("ACTIVE");
  const [search, setSearch] = useState("");
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [checkInOpen, setCheckInOpen] = useState(false);
  const [checkOutTarget, setCheckOutTarget] = useState<PlayingSession | null>(null);
  const [correctTarget, setCorrectTarget] = useState<PlayingSession | null>(null);
  const [detailSessionId, setDetailSessionId] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const activeQuery = useQuery({
    queryKey: ["sessions", "active"],
    queryFn: sessionService.getActiveSessions,
    refetchInterval: 5000,
  });

  const historyQuery = useQuery({
    queryKey: ["sessions", "all", search],
    queryFn: () => sessionService.listSessions({ search: search.trim() || undefined }),
    enabled: tab === "HISTORY",
  });

  const pauseMutation = useMutation({
    mutationFn: (sessionId: string) => sessionService.pauseSession(sessionId, "Paused by staff"),
    onSuccess: (s) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      showToast(`Paused ${s.customer_name}'s session.`, "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const resumeMutation = useMutation({
    mutationFn: (sessionId: string) => sessionService.resumeSession(sessionId, "Resumed by staff"),
    onSuccess: (s) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      showToast(`Resumed ${s.customer_name}'s session.`, "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const activeSessions = (activeQuery.data?.sessions ?? []).filter((s) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      s.customer_name.toLowerCase().includes(q) ||
      s.mobile_number.toLowerCase().includes(q) ||
      s.session_code.toLowerCase().includes(q) ||
      (s.booking_reference ?? "").toLowerCase().includes(q)
    );
  });

  const displayedSessions = tab === "ACTIVE" ? activeSessions : (historyQuery.data ?? []);
  const fetchedAtMs = activeQuery.dataUpdatedAt || Date.now();
  const attendancePath = user?.role.name === "ADMIN" ? "/admin/attendance" : "/staff/attendance";

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Live Playing Sessions</h2>
          <p className="text-sm text-zinc-500">
            Independent per-player timers calculated from authoritative UTC server timestamps
            (displayed in IST).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to={attendancePath}
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
          >
            <History className="h-4 w-4" />
            Attendance History
          </Link>
          <button
            type="button"
            onClick={() => setCheckInOpen(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <LogIn className="h-4 w-4" />
            Player Check-In
          </button>
        </div>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="inline-flex rounded-xl border border-[#E5E7EB] bg-zinc-50 p-1">
          <button
            type="button"
            onClick={() => setTab("ACTIVE")}
            className={`rounded-lg px-4 py-1.5 text-xs font-semibold ${
              tab === "ACTIVE" ? "bg-white text-red-700 shadow-sm" : "text-[#525252]"
            }`}
          >
            Active &amp; Paused ({activeQuery.data?.sessions.length ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setTab("HISTORY")}
            className={`rounded-lg px-4 py-1.5 text-xs font-semibold ${
              tab === "HISTORY" ? "bg-white text-red-700 shadow-sm" : "text-[#525252]"
            }`}
          >
            Session History
          </button>
        </div>

        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search player, phone, SES-..., or BK-..."
          className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm sm:w-80"
        />
      </div>

      {(tab === "ACTIVE" ? activeQuery.isLoading : historyQuery.isLoading) ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading playing sessions...
        </div>
      ) : displayedSessions.length === 0 ? (
        <EmptyState
          icon={Activity}
          title={tab === "ACTIVE" ? "No active playing sessions" : "No sessions found"}
          description={
            tab === "ACTIVE"
              ? "Check in a booked player to start an independent playing timer."
              : "No historical sessions match your search."
          }
          action={
            tab === "ACTIVE" ? (
              <button
                type="button"
                onClick={() => setCheckInOpen(true)}
                className="rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
              >
                Check In Player
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-4 py-3.5">Customer</th>
                  <th className="px-4 py-3.5">Phone</th>
                  <th className="px-4 py-3.5">Sport</th>
                  <th className="px-4 py-3.5">Booking / Plan</th>
                  <th className="px-4 py-3.5">Entry Time (IST)</th>
                  <th className="px-4 py-3.5">Allowance</th>
                  <th className="px-4 py-3.5">Active Played</th>
                  <th className="px-4 py-3.5">Remaining / Wallet</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {displayedSessions.map((session) => {
                  const timer = computeLiveTimer(session, nowMs, fetchedAtMs);
                  const displayStatus =
                    timer.isOvertime && session.session_status === "ACTIVE"
                      ? "OVERTIME"
                      : session.session_status;
                  return (
                    <tr
                      key={session.id}
                      className={
                        displayStatus === "OVERTIME" ? "bg-rose-50/40" : "hover:bg-zinc-50/70"
                      }
                    >
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-[#171717]">{session.customer_name}</div>
                        <div className="font-mono text-[11px] text-zinc-500">
                          {session.session_code}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-[#525252]">{session.mobile_number}</td>
                      <td className="px-4 py-3.5 font-medium text-zinc-800">{session.sport_name}</td>
                      <td className="px-4 py-3.5 text-xs">
                        {session.booking_reference ? (
                          <span className="font-mono text-red-700">{session.booking_reference}</span>
                        ) : session.is_membership_session ? (
                          <span className="font-medium text-emerald-700">
                            {session.membership_plan_name || "Membership"}
                          </span>
                        ) : (
                          <span className="text-zinc-500">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-[#525252]">
                        {formatTimeIST(session.check_in_at)}
                      </td>
                      <td className="px-4 py-3.5 text-xs font-medium text-zinc-700">
                        {session.session_mode === "MEMBERSHIP_OPEN" ? (
                          <span className="inline-flex rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                            Membership (Open)
                          </span>
                        ) : (
                          formatMinutesAsHours(session.allowed_minutes)
                        )}
                      </td>
                      <td className="px-4 py-3.5 font-mono text-xs font-semibold text-[#171717]">
                        <div>{formatHMS(timer.elapsedSeconds)}</div>
                        {session.session_status === "COMPLETED" &&
                        typeof session.membership_deducted_seconds === "number" ? (
                          <div className="font-sans text-[11px] font-normal text-zinc-500">
                            Deducted: {formatDurationDisplay(session.membership_deducted_seconds)}
                          </div>
                        ) : null}
                      </td>
                      <td className="px-4 py-3.5 font-mono text-xs font-bold">
                        {timer.overtimeSeconds > 0 ? (
                          <span className="text-rose-600">
                            +{formatHMS(timer.overtimeSeconds)} OT
                            {Number(session.additional_charge) > 0
                              ? ` (${formatCurrency(session.additional_charge)})`
                              : ""}
                          </span>
                        ) : session.session_mode === "MEMBERSHIP_OPEN" ? (
                          <span className="text-emerald-700">
                            {session.session_status === "COMPLETED"
                              ? `${session.membership_remaining_display || formatDurationDisplay(session.membership_remaining_seconds ?? 0)} wallet`
                              : `${formatDurationDisplay(timer.remainingSeconds)} left`}
                          </span>
                        ) : (
                          <span className="text-emerald-700">{formatHMS(timer.remainingSeconds)}</span>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge
                          label={displayStatus}
                          tone={
                            displayStatus === "COMPLETED"
                              ? "success"
                              : displayStatus === "OVERTIME" || displayStatus === "CANCELLED"
                                ? "danger"
                                : displayStatus === "PAUSED"
                                  ? "amber"
                                  : "indigo"
                          }
                        />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => setDetailSessionId(session.id)}
                            title="View session & attendance"
                            className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          {(session.session_status === "ACTIVE" ||
                            session.session_status === "OVERTIME") && (
                            <button
                              type="button"
                              disabled={pauseMutation.isPending}
                              onClick={() => pauseMutation.mutate(session.id)}
                              title="Pause session"
                              className="rounded-lg border border-amber-200 bg-amber-50 p-1.5 text-amber-700 hover:bg-amber-100"
                            >
                              <PauseCircle className="h-3.5 w-3.5" />
                            </button>
                          )}
                          {session.session_status === "PAUSED" && (
                            <button
                              type="button"
                              disabled={resumeMutation.isPending}
                              onClick={() => resumeMutation.mutate(session.id)}
                              title="Resume session"
                              className="rounded-lg border border-emerald-200 bg-emerald-50 p-1.5 text-emerald-700 hover:bg-emerald-100"
                            >
                              <PlayCircle className="h-3.5 w-3.5" />
                            </button>
                          )}
                          {session.session_status !== "COMPLETED" &&
                            session.session_status !== "CANCELLED" && (
                              <button
                                type="button"
                                onClick={() => setCheckOutTarget(session)}
                                title="Check Out Player (Biometric / Fallback)"
                                className="rounded-lg border border-red-200 bg-red-50 p-1.5 text-red-700 hover:bg-red-100"
                              >
                                <LogOut className="h-3.5 w-3.5" />
                              </button>
                            )}
                          <button
                            type="button"
                            onClick={() => setCorrectTarget(session)}
                            title="Correct session"
                            className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                          >
                            <Wrench className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <CheckInModal open={checkInOpen} onClose={() => setCheckInOpen(false)} />
      <CheckOutModal session={checkOutTarget} onClose={() => setCheckOutTarget(null)} />
      <ManualCorrectionModal session={correctTarget} onClose={() => setCorrectTarget(null)} />
      <SessionDetailDrawer
        sessionId={detailSessionId}
        onClose={() => setDetailSessionId(null)}
        onPause={(s) => pauseMutation.mutate(s.id)}
        onResume={(s) => resumeMutation.mutate(s.id)}
        onCheckOut={(s) => {
          setDetailSessionId(null);
          setCheckOutTarget(s);
        }}
        onCorrect={(s) => {
          setDetailSessionId(null);
          setCorrectTarget(s);
        }}
      />
    </div>
  );
}
