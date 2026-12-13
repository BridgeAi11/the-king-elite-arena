import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, Edit2, Plus, X } from "lucide-react";
import { billingService } from "../../services/billingService";
import { facilityService } from "../../services/facilityService";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatCurrency } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import type { MembershipPlan, MembershipPlanPayload } from "../../types/billing";
import { Select } from "../../components/ui/Select";

function PlanModal({
  open,
  editingPlan,
  isSubmitting,
  onClose,
  onSave,
}: {
  open: boolean;
  editingPlan: MembershipPlan | null;
  isSubmitting: boolean;
  onClose: () => void;
  onSave: (payload: MembershipPlanPayload) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [sportId, setSportId] = useState("");
  const [price, setPrice] = useState("1500");
  const [validityDays, setValidityDays] = useState("30");
  const [includedHours, setIncludedHours] = useState("30");
  const [graceHours, setGraceHours] = useState("0");
  const [additionalRate, setAdditionalRate] = useState("200");
  const [description, setDescription] = useState("");
  const [isActive, setIsActive] = useState(true);

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
    enabled: open,
  });
  const sports = sportsQuery.data ?? [];

  useEffect(() => {
    if (!open) return;
    if (editingPlan) {
      setName(editingPlan.name);
      setSportId(editingPlan.sport_id);
      setPrice(editingPlan.price);
      setValidityDays(String(editingPlan.validity_days));
      setIncludedHours(String(Number(editingPlan.included_hours)));
      setGraceHours(String(Number(editingPlan.grace_hours ?? 0)));
      setAdditionalRate(editingPlan.additional_hour_rate);
      setDescription(editingPlan.description ?? "");
      setIsActive(editingPlan.is_active);
    } else {
      setName("");
      setSportId(sports[0]?.id ?? "");
      setPrice("1500");
      setValidityDays("30");
      setIncludedHours("30");
      setGraceHours("0");
      setAdditionalRate("200");
      setDescription("");
      setIsActive(true);
    }
  }, [open, editingPlan, sports.length]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 sm:p-4" role="dialog" aria-modal="true">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-5 py-4 sm:px-6">
          <h3 className="text-base font-semibold text-[#171717]">
            {editingPlan ? `Edit Plan: ${editingPlan.name}` : "Create Membership Plan"}
          </h3>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-[#4B5563] hover:bg-[#F7F8FA]">
            <X className="h-5 w-5" />
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSave({
              name: name.trim(),
              sport_id: sportId,
              price: Number(price),
              validity_days: Number(validityDays),
              included_hours: Number(includedHours),
              grace_hours: Number(graceHours || 0),
              additional_hour_rate: Number(additionalRate),
              description: description.trim() || undefined,
              is_active: isActive,
            });
          }}
          className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6"
        >
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-zinc-700">Plan Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Badminton Monthly"
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-zinc-700">Sport</label>
              <Select
                disabled={Boolean(editingPlan)}
                value={sportId}
                onChange={(e) => setSportId(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm disabled:bg-zinc-100"
              >
                {sports.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-zinc-700">Price (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Validity (days)</label>
              <input
                type="number"
                min="1"
                required
                value={validityDays}
                onChange={(e) => setValidityDays(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Extra Hr (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={additionalRate}
                onChange={(e) => setAdditionalRate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Actual Hours</label>
              <input
                type="number"
                step="any"
                min="0.5"
                required
                value={includedHours}
                onChange={(e) => setIncludedHours(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Grace Hours</label>
              <input
                type="number"
                step="any"
                min="0"
                required
                value={graceHours}
                onChange={(e) => setGraceHours(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Total Available</label>
              <div className="mt-1 flex h-[38px] items-center rounded-xl border border-emerald-200 bg-emerald-50 px-3 text-sm font-bold text-emerald-800">
                {Number(((Number(includedHours) || 0) + (Number(graceHours) || 0)).toFixed(2))} hrs
              </div>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-zinc-700">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
            />
          </div>

          <label className="inline-flex items-center gap-2 text-sm text-zinc-700">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
            />
            Plan Active
          </label>

          <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
            <button type="button" onClick={onClose} className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]">
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-4 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : editingPlan ? "Save Plan" : "Create Plan"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function MembershipPlansPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [sportFilter, setSportFilter] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState<MembershipPlan | null>(null);

  const isAdmin = user?.role.name === "ADMIN";

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
  });

  const plansQuery = useQuery({
    queryKey: ["membership-plans", sportFilter],
    queryFn: () => billingService.listPlans({ sport_id: sportFilter || undefined }),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: MembershipPlanPayload) => {
      if (editingPlan) {
        const { sport_id: _sportId, ...updatePayload } = payload;
        return billingService.updatePlan(editingPlan.id, updatePayload);
      }
      return billingService.createPlan(payload);
    },
    onSuccess: async (saved) => {
      queryClient.setQueryData<MembershipPlan[]>(
        ["membership-plans", sportFilter],
        (prev) => {
          if (!prev) return prev;
          const exists = prev.some((p) => p.id === saved.id);
          if (exists) {
            return prev.map((p) => (p.id === saved.id ? saved : p));
          }
          if (!sportFilter || sportFilter === saved.sport_id) {
            return [saved, ...prev];
          }
          return prev;
        }
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["membership-plans"] }),
        queryClient.invalidateQueries({ queryKey: ["public", "membership-plans"] }),
        queryClient.invalidateQueries({ queryKey: ["public", "membership-plan", saved.id] }),
      ]);
      showToast(`Saved plan '${saved.name}'.`, "success");
      setModalOpen(false);
      setEditingPlan(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const plans = plansQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-[#171717]">Membership Plans</h2>
          <p className="text-sm text-zinc-500">
            Sport-specific plans for Badminton and Pickleball. Historical customer purchases remain
            unaffected by plan edits.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 w-full sm:w-auto">
          <Select
            value={sportFilter}
            onChange={(e) => setSportFilter(e.target.value)}
            aria-label="Filter by sport"
            wrapperClassName="w-full sm:w-44"
            className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Sports</option>
            {(sportsQuery.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>
          {isAdmin ? (
            <button
              type="button"
              onClick={() => {
                setEditingPlan(null);
                setModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
            >
              <Plus className="h-4 w-4" />
              New Plan
            </button>
          ) : null}
        </div>
      </div>

      {plansQuery.isLoading ? (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-8 text-center text-sm text-zinc-500">
          Loading membership plans...
        </div>
      ) : plansQuery.isError ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {extractApiError(plansQuery.error)}
        </div>
      ) : plans.length === 0 ? (
        <EmptyState
          icon={Award}
          title="No membership plans configured"
          description="Create Badminton or Pickleball membership plans to assign to customers."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {plans.map((plan) => (
            <div
              key={plan.id}
              className="flex flex-col justify-between rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <StatusBadge label={plan.sport_name} tone="indigo" />
                    <h3 className="mt-2 text-lg font-bold text-[#171717]">{plan.name}</h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      label={plan.is_active ? "Active" : "Inactive"}
                      tone={plan.is_active ? "success" : "danger"}
                    />
                    {isAdmin ? (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingPlan(plan);
                          setModalOpen(true);
                        }}
                        className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        title="Edit plan"
                      >
                        <Edit2 className="h-4 w-4" />
                      </button>
                    ) : null}
                  </div>
                </div>
                {plan.description ? (
                  <p className="mt-2 text-xs text-zinc-500">{plan.description}</p>
                ) : null}
              </div>

              <div className="mt-5 space-y-2 rounded-xl bg-zinc-50 p-3 text-xs">
                <div className="grid grid-cols-2 gap-2 text-center">
                  <div>
                    <p className="text-zinc-500">Price</p>
                    <p className="mt-0.5 font-bold text-[#171717]">{formatCurrency(plan.price)}</p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Validity</p>
                    <p className="mt-0.5 font-bold text-[#171717]">{plan.validity_days} days</p>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 border-t border-zinc-200 pt-2 text-center">
                  <div>
                    <p className="text-zinc-500">Actual Hrs</p>
                    <p className="mt-0.5 font-bold text-[#171717]">{Number(plan.included_hours)} hrs</p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Grace Hrs</p>
                    <p className="mt-0.5 font-bold text-amber-700">+{Number(plan.grace_hours ?? 0)} hrs</p>
                  </div>
                  <div>
                    <p className="text-zinc-500">Total Hrs</p>
                    <p className="mt-0.5 font-bold text-emerald-700">
                      {Number(plan.total_available_hours ?? plan.included_hours)} hrs
                    </p>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <PlanModal
        open={modalOpen}
        editingPlan={editingPlan}
        isSubmitting={saveMutation.isPending}
        onClose={() => {
          setModalOpen(false);
          setEditingPlan(null);
        }}
        onSave={async (payload) => {
          await saveMutation.mutateAsync(payload);
        }}
      />
    </div>
  );
}
