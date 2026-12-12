import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { AlertTriangle, Building2, Clock, LogIn, Settings } from "lucide-react";
import { sessionService } from "../../services/sessionService";
import { useAuth } from "../../hooks/useAuth";
import { extractApiError, formatHMS, formatTimeIST } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { CheckInModal } from "../../features/sessions/CheckInModal";

export function FacilityOccupancyPage() {
  const { user } = useAuth();
  const [checkInOpen, setCheckInOpen] = useState(false);

  const occupancyQuery = useQuery({
    queryKey: ["facility-occupancy"],
    queryFn: sessionService.getFacilityOccupancy,
    refetchInterval: 5000,
  });

  const data = occupancyQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Shared Facility Occupancy</h2>
          <p className="text-sm text-zinc-500">
            Sport-level live player capacity tracking (no fixed court-level assignment).
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {user?.role.name === "ADMIN" ? (
            <Link
              to="/admin/capacity-settings"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
            >
              <Settings className="h-4 w-4" />
              Configure Capacity
            </Link>
          ) : null}
          <button
            type="button"
            onClick={() => setCheckInOpen(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <LogIn className="h-4 w-4" />
            Check-In Player
          </button>
        </div>
      </div>

      {occupancyQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading live facility occupancy...
        </div>
      ) : occupancyQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(occupancyQuery.error)}
        </div>
      ) : data ? (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {data.sports.map((sport) => {
              const barPct = Math.min(100, sport.utilization_pct);
              const barColor =
                sport.current_occupancy >= sport.max_players
                  ? "bg-rose-600"
                  : barPct >= 80
                    ? "bg-amber-500"
                    : "bg-[#E52424]";
              return (
                <div
                  key={sport.sport_id}
                  className="rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-2.5">
                      <div className="rounded-xl bg-red-50 p-2.5 text-[#E52424]">
                        <Building2 className="h-5 w-5" />
                      </div>
                      <div>
                        <h3 className="text-base font-bold uppercase tracking-wide text-[#171717]">
                          {sport.sport_name}
                        </h3>
                        <p className="text-xs text-zinc-500">
                          {sport.current_occupancy} / {sport.max_players} players inside
                        </p>
                      </div>
                    </div>
                    <StatusBadge
                      label={`${sport.available_capacity} Available`}
                      tone={sport.available_capacity === 0 ? "danger" : "success"}
                    />
                  </div>

                  <div className="mt-4 h-3 w-full overflow-hidden rounded-full bg-zinc-100">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${barPct}%` }}
                    />
                  </div>

                  <div className="mt-4 grid grid-cols-4 gap-2 text-center text-xs">
                    <div className="rounded-lg bg-zinc-50 p-2">
                      <p className="text-zinc-500">Active</p>
                      <p className="font-bold text-[#171717]">{sport.active_count}</p>
                    </div>
                    <div className="rounded-lg bg-zinc-50 p-2">
                      <p className="text-zinc-500">Paused</p>
                      <p className="font-bold text-amber-700">{sport.paused_count}</p>
                    </div>
                    <div className="rounded-lg bg-zinc-50 p-2">
                      <p className="text-zinc-500">Nearing End</p>
                      <p className="font-bold text-red-700">{sport.nearing_completion_count}</p>
                    </div>
                    <div className="rounded-lg bg-zinc-50 p-2">
                      <p className="text-zinc-500">Overtime</p>
                      <p className="font-bold text-rose-600">{sport.overtime_count}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm">
              <div className="flex items-center gap-2 text-sm font-bold text-[#171717]">
                <AlertTriangle className="h-4 w-4 text-rose-600" />
                <span>Overtime &amp; Nearing Completion Alerts</span>
              </div>
              {data.overtime_sessions.length === 0 && data.nearing_completion.length === 0 ? (
                <p className="mt-4 text-xs text-zinc-500">
                  No players currently in overtime or within 15 minutes of completion.
                </p>
              ) : (
                <div className="mt-3 space-y-2">
                  {data.overtime_sessions.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <p className="font-bold text-rose-900">
                          {s.customer_name} &middot; {s.sport_name}
                        </p>
                        <p className="text-rose-700">{s.session_code}</p>
                      </div>
                      <span className="font-mono font-bold text-rose-700">
                        +{formatHMS(s.overtime_seconds)} OT
                      </span>
                    </div>
                  ))}
                  {data.nearing_completion.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <p className="font-bold text-amber-900">
                          {s.customer_name} &middot; {s.sport_name}
                        </p>
                        <p className="text-amber-700">{s.session_code}</p>
                      </div>
                      <span className="font-mono font-bold text-amber-800">
                        {formatHMS(s.remaining_seconds)} left
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm">
              <div className="flex items-center gap-2 text-sm font-bold text-[#171717]">
                <Clock className="h-4 w-4 text-[#E52424]" />
                <span>Recent Check-Ins &amp; Check-Outs</span>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-semibold uppercase text-zinc-500">Checked In</p>
                  <div className="mt-2 space-y-1.5">
                    {data.recent_check_ins.length === 0 ? (
                      <p className="text-xs text-zinc-400">None active</p>
                    ) : (
                      data.recent_check_ins.slice(0, 5).map((s) => (
                        <div key={s.id} className="rounded-lg bg-zinc-50 px-2.5 py-1.5 text-xs">
                          <p className="font-semibold text-[#171717]">{s.customer_name}</p>
                          <p className="text-zinc-500">
                            {s.sport_name} &middot; {formatTimeIST(s.check_in_at)}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase text-zinc-500">Recently Exited</p>
                  <div className="mt-2 space-y-1.5">
                    {data.recent_check_outs.length === 0 ? (
                      <p className="text-xs text-zinc-400">No recent exits</p>
                    ) : (
                      data.recent_check_outs.slice(0, 5).map((s) => (
                        <div key={s.id} className="rounded-lg bg-zinc-50 px-2.5 py-1.5 text-xs">
                          <p className="font-semibold text-[#171717]">{s.customer_name}</p>
                          <p className="text-zinc-500">
                            {s.sport_name} &middot; {formatTimeIST(s.check_out_at)}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </>
      ) : null}

      <CheckInModal open={checkInOpen} onClose={() => setCheckInOpen(false)} />
    </div>
  );
}
