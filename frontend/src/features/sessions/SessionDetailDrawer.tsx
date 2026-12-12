import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock, History, PauseCircle, PlayCircle, Wrench, X } from "lucide-react";
import { sessionService } from "../../services/sessionService";
import {
  computeLiveTimer,
  formatCurrency,
  formatDateTime,
  formatDurationDisplay,
  formatHMS,
  formatMinutesAsHours,
  formatTimeIST,
} from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { PlayingSession } from "../../types/session";

interface SessionDetailDrawerProps {
  sessionId: string | null;
  onClose: () => void;
  onPause: (session: PlayingSession) => void;
  onResume: (session: PlayingSession) => void;
  onCheckOut: (session: PlayingSession) => void;
  onCorrect: (session: PlayingSession) => void;
}

export function SessionDetailDrawer({
  sessionId,
  onClose,
  onPause,
  onResume,
  onCheckOut,
  onCorrect,
}: SessionDetailDrawerProps) {
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    if (!sessionId) return;
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [sessionId]);

  const sessionQuery = useQuery({
    queryKey: ["session-detail", sessionId],
    queryFn: () => sessionService.getSession(sessionId!),
    enabled: Boolean(sessionId),
    refetchInterval: 5000,
  });

  const attendanceQuery = useQuery({
    queryKey: ["attendance", "session", sessionId],
    queryFn: () => sessionService.listAttendance({ session_id: sessionId! }),
    enabled: Boolean(sessionId),
  });

  if (!sessionId) return null;

  const session = sessionQuery.data;
  const fetchedAtClientMs = sessionQuery.dataUpdatedAt || Date.now();
  const live = session ? computeLiveTimer(session, nowMs, fetchedAtClientMs) : null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-6 py-4">
          <div className="flex items-center gap-2">
            <Clock className="h-5 w-5 text-[#E52424]" />
            <div>
              <h2 className="text-base font-bold text-[#171717]">
                {session ? session.session_code : "Session Details"}
              </h2>
              <p className="text-xs text-zinc-500">
                Authoritative UTC server timestamps &middot; Displayed in Asia/Kolkata (IST)
              </p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {sessionQuery.isLoading ? (
            <p className="text-sm text-zinc-500">Loading session details...</p>
          ) : session && live ? (
            <>
              <div className="rounded-xl border border-[#E5E7EB] bg-zinc-50 p-5">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-lg font-bold text-[#171717]">{session.customer_name}</h3>
                    <p className="text-xs text-zinc-500">
                      {session.customer_code} &middot; {session.mobile_number} &middot;{" "}
                      {session.sport_name}
                    </p>
                    {session.booking_reference ? (
                      <p className="mt-1 text-xs font-medium text-red-700">
                        Booking: {session.booking_reference}
                      </p>
                    ) : session.is_membership_session ? (
                      <p className="mt-1 text-xs font-medium text-emerald-700">
                        Membership: {session.membership_plan_name || "Active Wallet"}
                      </p>
                    ) : null}
                  </div>
                  <StatusBadge
                    label={live.isOvertime && session.session_status === "ACTIVE" ? "OVERTIME" : session.session_status}
                    tone={
                      session.session_status === "COMPLETED"
                        ? "success"
                        : live.isOvertime
                          ? "danger"
                          : session.session_status === "PAUSED"
                            ? "amber"
                            : "indigo"
                    }
                  />
                </div>

                <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl bg-white p-3.5 text-center">
                  <div>
                    <p className="text-[11px] uppercase text-zinc-500">Active Played</p>
                    <p className="mt-0.5 font-mono text-base font-bold text-[#171717]">
                      {formatHMS(live.elapsedSeconds)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] uppercase text-zinc-500">
                      {session.is_membership_session ? "Wallet Remaining" : "Remaining"}
                    </p>
                    <p className="mt-0.5 font-mono text-base font-bold text-emerald-700">
                      {session.session_mode === "MEMBERSHIP_OPEN"
                        ? formatDurationDisplay(
                            session.session_status === "COMPLETED"
                              ? (session.membership_remaining_seconds ?? 0)
                              : live.remainingSeconds
                          )
                        : formatHMS(live.remainingSeconds)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] uppercase text-zinc-500">Overtime</p>
                    <p className="mt-0.5 font-mono text-base font-bold text-rose-600">
                      {formatHMS(live.overtimeSeconds)}
                    </p>
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <p className="text-zinc-500">Check-In (IST)</p>
                    <p className="font-semibold text-[#171717]">{formatTimeIST(session.check_in_at)}</p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Expected End (IST)</p>
                    <p className="font-semibold text-[#171717]">
                      {session.session_mode === "MEMBERSHIP_OPEN"
                        ? "Open (Membership Meter)"
                        : formatTimeIST(session.expected_end_at)}
                    </p>
                  </div>
                  <div>
                    <p className="text-zinc-500">
                      {session.session_mode === "MEMBERSHIP_OPEN" ? "Session Mode" : "Allocated"}
                    </p>
                    <p className="font-semibold text-[#171717]">
                      {session.session_mode === "MEMBERSHIP_OPEN"
                        ? "Membership (Open)"
                        : formatMinutesAsHours(session.allowed_minutes)}
                    </p>
                  </div>
                  <div>
                    <p className="text-zinc-500">
                      {session.is_membership_session
                        ? "Membership Deducted / OT Charge"
                        : "Paused Total / Overtime Charge"}
                    </p>
                    <p className="font-semibold text-[#171717]">
                      {session.is_membership_session &&
                      typeof session.membership_deducted_seconds === "number"
                        ? `${formatDurationDisplay(session.membership_deducted_seconds)} (${Math.floor(session.total_paused_seconds / 60)}m paused)`
                        : `${Math.floor(session.total_paused_seconds / 60)}m paused`}{" "}
                      / {formatCurrency(session.additional_charge)}
                    </p>
                  </div>
                </div>
              </div>

              {session.session_status !== "COMPLETED" && session.session_status !== "CANCELLED" ? (
                <div className="flex flex-wrap gap-2">
                  {session.session_status === "PAUSED" ? (
                    <button
                      type="button"
                      onClick={() => onResume(session)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <PlayCircle className="h-4 w-4" />
                      Resume Session
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => onPause(session)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      <PauseCircle className="h-4 w-4" />
                      Pause Session
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => onCheckOut(session)}
                    className="rounded-xl bg-[#E52424] px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700"
                  >
                    Check-Out
                  </button>
                  <button
                    type="button"
                    onClick={() => onCorrect(session)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                  >
                    <Wrench className="h-3.5 w-3.5" />
                    Manual Correction
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => onCorrect(session)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                >
                  <Wrench className="h-3.5 w-3.5" />
                  Apply Timestamp Correction
                </button>
              )}

              <section>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-[#171717]">
                  <History className="h-4 w-4 text-[#E52424]" />
                  <span>Immutable Attendance Timeline</span>
                </div>
                <div className="space-y-2">
                  {(attendanceQuery.data ?? []).map((ev) => (
                    <div key={ev.id} className="rounded-xl border border-[#E5E7EB] p-3 text-xs">
                      <div className="flex items-center justify-between">
                        <StatusBadge label={ev.event_type} tone="indigo" />
                        <span className="text-zinc-500">{formatDateTime(ev.event_timestamp)}</span>
                      </div>
                      <p className="mt-1.5 text-[#525252]">
                        Mode: <span className="font-medium">{ev.verification_mode}</span>
                        {ev.recorded_by_name ? ` · By ${ev.recorded_by_name}` : ""}
                      </p>
                      {ev.reason ? (
                        <p className="mt-1 rounded bg-zinc-50 px-2 py-1 text-zinc-700">{ev.reason}</p>
                      ) : null}
                    </div>
                  ))}
                </div>
              </section>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
