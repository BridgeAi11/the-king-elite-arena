import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save, ShieldCheck } from "lucide-react";
import { sessionService } from "../../services/sessionService";
import { useToast } from "../../context/ToastContext";
import { extractApiError } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import type { SportOccupancy } from "../../types/session";

function CapacityRowCard({
  sport,
  onSave,
  isSaving,
}: {
  sport: SportOccupancy;
  onSave: (
    sportId: string,
    payload: {
      max_players: number;
      allow_admin_override: boolean;
      reentry_window_minutes: number;
      session_expiry_hours: number;
    }
  ) => Promise<void>;
  isSaving: boolean;
}) {
  const [maxPlayers, setMaxPlayers] = useState(String(sport.max_players));
  const [allowOverride, setAllowOverride] = useState(sport.allow_admin_override);
  const [reentryWindow, setReentryWindow] = useState(String(sport.reentry_window_minutes));
  const [expiryHours, setExpiryHours] = useState(String(sport.session_expiry_hours));

  useEffect(() => {
    setMaxPlayers(String(sport.max_players));
    setAllowOverride(sport.allow_admin_override);
    setReentryWindow(String(sport.reentry_window_minutes));
    setExpiryHours(String(sport.session_expiry_hours));
  }, [sport]);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSave(sport.sport_id, {
          max_players: Number(maxPlayers),
          allow_admin_override: allowOverride,
          reentry_window_minutes: Number(reentryWindow),
          session_expiry_hours: Number(expiryHours),
        });
      }}
      className="rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm"
    >
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-[#171717]">{sport.sport_name}</h3>
          <p className="text-xs text-zinc-500">
            Current occupancy: {sport.current_occupancy} / {sport.max_players} inside
          </p>
        </div>
        <StatusBadge
          label={allowOverride ? "Override Allowed" : "Strict Limit"}
          tone={allowOverride ? "indigo" : "amber"}
        />
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div>
          <label className="block text-xs font-semibold uppercase text-zinc-500">
            Max Players
          </label>
          <input
            type="number"
            min="1"
            max="500"
            required
            value={maxPlayers}
            onChange={(e) => setMaxPlayers(e.target.value)}
            className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold uppercase text-zinc-500">
            Re-entry Window (mins)
          </label>
          <input
            type="number"
            min="0"
            max="1440"
            required
            value={reentryWindow}
            onChange={(e) => setReentryWindow(e.target.value)}
            className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold uppercase text-zinc-500">
            Session Expiry (hrs)
          </label>
          <input
            type="number"
            min="1"
            max="72"
            required
            value={expiryHours}
            onChange={(e) => setExpiryHours(e.target.value)}
            className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-4 border-t border-zinc-100 pt-4">
        <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-zinc-700">
          <input
            type="checkbox"
            checked={allowOverride}
            onChange={(e) => setAllowOverride(e.target.checked)}
            className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
          />
          <ShieldCheck className="h-4 w-4 text-[#E52424]" />
          Allow Admin Capacity Override (with mandatory reason)
        </label>

        <button
          type="submit"
          disabled={isSaving}
          className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
        >
          <Save className="h-4 w-4" />
          Save Policy
        </button>
      </div>
    </form>
  );
}

export function CapacitySettingsPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const capacitiesQuery = useQuery({
    queryKey: ["facility-capacities"],
    queryFn: sessionService.listCapacities,
  });

  const updateMutation = useMutation({
    mutationFn: ({
      sportId,
      payload,
    }: {
      sportId: string;
      payload: Parameters<typeof sessionService.updateCapacity>[1];
    }) => sessionService.updateCapacity(sportId, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["facility-capacities"] });
      queryClient.invalidateQueries({ queryKey: ["facility-occupancy"] });
      showToast(`Updated capacity & re-entry policy for ${updated.sport_name}.`, "success");
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-[#171717]">Capacity &amp; Re-Entry Policy</h2>
        <p className="text-sm text-zinc-500">
          Configure sport-level player capacity limits, pause/resume re-entry windows, and session
          expiry hours.
        </p>
      </div>

      {capacitiesQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading capacity policies...
        </div>
      ) : capacitiesQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(capacitiesQuery.error)}
        </div>
      ) : (
        <div className="space-y-4">
          {(capacitiesQuery.data ?? []).map((sport) => (
            <CapacityRowCard
              key={sport.sport_id}
              sport={sport}
              isSaving={updateMutation.isPending}
              onSave={async (sportId, payload) => {
                await updateMutation.mutateAsync({ sportId, payload });
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
