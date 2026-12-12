import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit2, IndianRupee, Plus, Settings, X } from "lucide-react";
import { facilityService } from "../../services/facilityService";
import { useToast } from "../../context/ToastContext";
import { extractApiError, formatCurrency, formatDate } from "../../utils/format";
import { StatusBadge } from "../../components/StatusBadge";
import { EmptyState } from "../../components/EmptyState";
import type {
  PricingRule,
  PricingRuleCreatePayload,
  PricingRuleUpdatePayload,
  Sport,
  SportCreatePayload,
  SportUpdatePayload,
} from "../../types/facility";
import { Select } from "../../components/ui/Select";

function SportModal({
  open,
  editingSport,
  isSubmitting,
  onClose,
  onSave,
}: {
  open: boolean;
  editingSport: Sport | null;
  isSubmitting: boolean;
  onClose: () => void;
  onSave: (payload: SportCreatePayload | SportUpdatePayload) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [hourlyRate, setHourlyRate] = useState("250");
  const [overtimeRate, setOvertimeRate] = useState("300");
  const [minBillable, setMinBillable] = useState("60");
  const [increment, setIncrement] = useState("30");
  const [maxPlayers, setMaxPlayers] = useState("20");
  const [membershipEligible, setMembershipEligible] = useState(true);
  const [isActive, setIsActive] = useState(true);

  useEffect(() => {
    if (!open) return;
    if (editingSport) {
      setName(editingSport.name);
      setDescription(editingSport.description ?? "");
      setHourlyRate(editingSport.hourly_rate);
      setOvertimeRate(editingSport.overtime_rate_per_hour);
      setMinBillable(String(editingSport.min_billable_minutes));
      setIncrement(String(editingSport.billing_increment_minutes));
      setMaxPlayers(String(editingSport.capacity?.max_players ?? 16));
      setMembershipEligible(editingSport.membership_eligible);
      setIsActive(editingSport.is_active);
    } else {
      setName("");
      setDescription("");
      setHourlyRate("250");
      setOvertimeRate("300");
      setMinBillable("60");
      setIncrement("30");
      setMaxPlayers("16");
      setMembershipEligible(true);
      setIsActive(true);
    }
  }, [open, editingSport]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSave({
      name: name.trim(),
      description: description.trim() || undefined,
      hourly_rate: Number(hourlyRate),
      overtime_rate_per_hour: Number(overtimeRate),
      min_billable_minutes: Number(minBillable),
      billing_increment_minutes: Number(increment),
      max_players: Number(maxPlayers),
      membership_eligible: membershipEligible,
      is_active: isActive,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 sm:p-4" role="dialog" aria-modal="true">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-5 py-4 sm:px-6">
          <h3 className="text-base font-semibold text-[#171717]">
            {editingSport ? `Edit Sport: ${editingSport.name}` : "Add New Sport"}
          </h3>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-[#4B5563] hover:bg-[#F7F8FA]">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6">
          <div>
            <label className="block text-sm font-medium text-zinc-700">Sport Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Badminton"
              className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-zinc-700">Hourly Rate (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={hourlyRate}
                onChange={(e) => setHourlyRate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-zinc-700">Overtime Rate / hr (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={overtimeRate}
                onChange={(e) => setOvertimeRate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-zinc-700">Min Billable (mins)</label>
              <input
                type="number"
                min="15"
                step="15"
                required
                value={minBillable}
                onChange={(e) => setMinBillable(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Increment (mins)</label>
              <input
                type="number"
                min="5"
                step="5"
                required
                value={increment}
                onChange={(e) => setIncrement(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Max Players</label>
              <input
                type="number"
                min="1"
                required
                value={maxPlayers}
                onChange={(e) => setMaxPlayers(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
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

          <div className="flex items-center gap-6">
            <label className="inline-flex items-center gap-2 text-sm text-zinc-700">
              <input
                type="checkbox"
                checked={membershipEligible}
                onChange={(e) => setMembershipEligible(e.target.checked)}
                className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
              />
              Membership Eligible
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-zinc-700">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
              />
              Active
            </label>
          </div>

          <div className="flex flex-col-reverse gap-2.5 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:justify-end">
            <button type="button" onClick={onClose} className="inline-flex h-10 items-center justify-center rounded-lg border border-[#E5E7EB] px-4 text-sm font-medium text-[#171717] hover:bg-[#F7F8FA]">
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-[#E52424] px-4 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : editingSport ? "Save Sport" : "Create Sport"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function PricingRuleModal({
  open,
  sports,
  editingRule,
  isSubmitting,
  onClose,
  onSave,
}: {
  open: boolean;
  sports: Sport[];
  editingRule: PricingRule | null;
  isSubmitting: boolean;
  onClose: () => void;
  onSave: (payload: PricingRuleCreatePayload | PricingRuleUpdatePayload) => Promise<void>;
}) {
  const [sportId, setSportId] = useState("");
  const [ruleName, setRuleName] = useState("");
  const [hourlyRate, setHourlyRate] = useState("250");
  const [increment, setIncrement] = useState("30");
  const [minimumCharge, setMinimumCharge] = useState("250");
  const [overtimeRate, setOvertimeRate] = useState("300");
  const [gracePeriod, setGracePeriod] = useState("10");
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [effectiveTo, setEffectiveTo] = useState("");
  const [isActive, setIsActive] = useState(true);

  useEffect(() => {
    if (!open) return;
    if (editingRule) {
      setSportId(editingRule.sport_id);
      setRuleName(editingRule.rule_name);
      setHourlyRate(editingRule.hourly_rate);
      setIncrement(String(editingRule.billing_increment_minutes));
      setMinimumCharge(editingRule.minimum_charge);
      setOvertimeRate(editingRule.overtime_rate_per_hour);
      setGracePeriod(String(editingRule.grace_period_minutes));
      setEffectiveFrom(editingRule.effective_from ?? "");
      setEffectiveTo(editingRule.effective_to ?? "");
      setIsActive(editingRule.is_active);
    } else {
      setSportId(sports[0]?.id ?? "");
      setRuleName("");
      setHourlyRate(sports[0]?.hourly_rate ?? "250");
      setIncrement("30");
      setMinimumCharge(sports[0]?.hourly_rate ?? "250");
      setOvertimeRate(sports[0]?.overtime_rate_per_hour ?? "300");
      setGracePeriod("10");
      setEffectiveFrom("");
      setEffectiveTo("");
      setIsActive(true);
    }
  }, [open, editingRule, sports]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const base = {
      rule_name: ruleName.trim(),
      hourly_rate: Number(hourlyRate),
      billing_increment_minutes: Number(increment),
      minimum_charge: Number(minimumCharge),
      overtime_rate_per_hour: Number(overtimeRate),
      grace_period_minutes: Number(gracePeriod),
      overtime_billing_unit_minutes: 30,
      fixed_penalty_amount: 0,
      effective_from: effectiveFrom || null,
      effective_to: effectiveTo || null,
      allow_membership_overtime_deduction: true,
      allow_staff_extension: true,
      is_active: isActive,
    };
    if (editingRule) {
      await onSave(base);
    } else {
      await onSave({ ...base, sport_id: sportId });
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 sm:p-4" role="dialog" aria-modal="true">
      <div className="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] px-5 py-4 sm:px-6">
          <h3 className="text-base font-semibold text-[#171717]">
            {editingRule ? "Edit Pricing Rule" : "Add Pricing Rule"}
          </h3>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-[#4B5563] hover:bg-[#F7F8FA]">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-zinc-700">Sport</label>
              <Select
                disabled={Boolean(editingRule)}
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
            <div>
              <label className="block text-sm font-medium text-zinc-700">Rule Name</label>
              <input
                type="text"
                required
                value={ruleName}
                onChange={(e) => setRuleName(e.target.value)}
                placeholder="e.g., Peak Evening Rate"
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-zinc-700">Hourly Rate (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={hourlyRate}
                onChange={(e) => setHourlyRate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Min Charge (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={minimumCharge}
                onChange={(e) => setMinimumCharge(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Increment (mins)</label>
              <input
                type="number"
                min="5"
                step="5"
                required
                value={increment}
                onChange={(e) => setIncrement(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-zinc-700">Overtime / hr (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={overtimeRate}
                onChange={(e) => setOvertimeRate(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Grace Period (mins)</label>
              <input
                type="number"
                min="0"
                required
                value={gracePeriod}
                onChange={(e) => setGracePeriod(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-zinc-700">Effective From</label>
              <input
                type="date"
                value={effectiveFrom}
                onChange={(e) => setEffectiveFrom(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-700">Effective To</label>
              <input
                type="date"
                value={effectiveTo}
                onChange={(e) => setEffectiveTo(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-sm text-zinc-700">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-zinc-300 text-[#E52424]"
            />
            Rule Active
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
              {isSubmitting ? "Saving..." : editingRule ? "Save Rule" : "Create Rule"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function SportsPricingPage() {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [sportModalOpen, setSportModalOpen] = useState(false);
  const [editingSport, setEditingSport] = useState<Sport | null>(null);
  const [ruleModalOpen, setRuleModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<PricingRule | null>(null);

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
  });

  const pricingQuery = useQuery({
    queryKey: ["pricing-rules"],
    queryFn: () => facilityService.listPricingRules(),
  });

  const saveSportMutation = useMutation({
    mutationFn: async (payload: SportCreatePayload | SportUpdatePayload) => {
      if (editingSport) {
        return facilityService.updateSport(editingSport.id, payload as SportUpdatePayload);
      }
      return facilityService.createSport(payload as SportCreatePayload);
    },
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ["sports"] });
      queryClient.invalidateQueries({ queryKey: ["pricing-rules"] });
      showToast(`Saved sport '${saved.name}'.`, "success");
      setSportModalOpen(false);
      setEditingSport(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const saveRuleMutation = useMutation({
    mutationFn: async (payload: PricingRuleCreatePayload | PricingRuleUpdatePayload) => {
      if (editingRule) {
        return facilityService.updatePricingRule(editingRule.id, payload as PricingRuleUpdatePayload);
      }
      return facilityService.createPricingRule(payload as PricingRuleCreatePayload);
    },
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ["pricing-rules"] });
      queryClient.invalidateQueries({ queryKey: ["sports"] });
      showToast(`Saved pricing rule '${saved.rule_name}'.`, "success");
      setRuleModalOpen(false);
      setEditingRule(null);
    },
    onError: (err) => showToast(extractApiError(err), "error"),
  });

  const sports = sportsQuery.data ?? [];
  const rules = pricingQuery.data ?? [];

  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-xl font-bold text-[#171717]">Sports &amp; Capacity Configuration</h2>
            <p className="text-sm text-zinc-500">
              Configure shared sports, minimum billable durations, increments, and player capacity.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setEditingSport(null);
              setSportModalOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-[#E52424] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-red-700"
          >
            <Plus className="h-4 w-4" />
            Add Sport
          </button>
        </div>

        {sportsQuery.isLoading ? (
          <div className="rounded-xl border border-[#E5E7EB] bg-white p-6 text-sm text-zinc-500">
            Loading sports...
          </div>
        ) : sports.length === 0 ? (
          <EmptyState
            icon={Settings}
            title="No sports configured"
            description="Add Badminton or Pickleball to enable bookings."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {sports.map((sport) => (
              <div
                key={sport.id}
                className="flex flex-col justify-between rounded-xl border border-[#E5E7EB] bg-white p-6 shadow-sm"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-lg font-bold text-[#171717]">{sport.name}</h3>
                        <StatusBadge
                          label={sport.is_active ? "Active" : "Inactive"}
                          tone={sport.is_active ? "success" : "danger"}
                        />
                      </div>
                      <p className="mt-1 text-xs text-zinc-500">{sport.description || "Shared court sport"}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setEditingSport(sport);
                        setSportModalOpen(true);
                      }}
                      className="rounded-lg border border-[#E5E7EB] p-2 text-[#525252] hover:bg-zinc-100"
                      title="Edit sport"
                    >
                      <Edit2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 rounded-xl bg-zinc-50 p-3.5 text-xs sm:grid-cols-4">
                    <div>
                      <p className="text-zinc-500">Hourly Rate</p>
                      <p className="mt-0.5 font-bold text-[#171717]">{formatCurrency(sport.hourly_rate)}</p>
                    </div>
                    <div>
                      <p className="text-zinc-500">Overtime / hr</p>
                      <p className="mt-0.5 font-bold text-[#171717]">{formatCurrency(sport.overtime_rate_per_hour)}</p>
                    </div>
                    <div>
                      <p className="text-zinc-500">Min / Increment</p>
                      <p className="mt-0.5 font-bold text-[#171717]">
                        {sport.min_billable_minutes}m / {sport.billing_increment_minutes}m
                      </p>
                    </div>
                    <div>
                      <p className="text-zinc-500">Max Players</p>
                      <p className="mt-0.5 font-bold text-[#171717]">{sport.capacity?.max_players ?? "—"}</p>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h3 className="text-lg font-bold text-[#171717]">Pricing Rules</h3>
            <p className="text-sm text-zinc-500">
              All booking amounts are calculated server-side in Decimal precision using active rules.
            </p>
          </div>
          <button
            type="button"
            disabled={sports.length === 0}
            onClick={() => {
              setEditingRule(null);
              setRuleModalOpen(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50"
          >
            <IndianRupee className="h-4 w-4" />
            Add Pricing Rule
          </button>
        </div>

        <div className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
              <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                <tr>
                  <th className="px-6 py-3.5">Rule &amp; Sport</th>
                  <th className="px-6 py-3.5">Hourly Rate</th>
                  <th className="px-6 py-3.5">Min Charge</th>
                  <th className="px-6 py-3.5">Increment</th>
                  <th className="px-6 py-3.5">Effective Window</th>
                  <th className="px-6 py-3.5">Status</th>
                  <th className="px-6 py-3.5 text-right">Edit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {rules.map((rule) => (
                  <tr key={rule.id} className="hover:bg-zinc-50/70">
                    <td className="px-6 py-4">
                      <div className="font-semibold text-[#171717]">{rule.rule_name}</div>
                      <div className="text-xs text-zinc-500">{rule.sport_name}</div>
                    </td>
                    <td className="px-6 py-4 font-medium">{formatCurrency(rule.hourly_rate)}</td>
                    <td className="px-6 py-4">{formatCurrency(rule.minimum_charge)}</td>
                    <td className="px-6 py-4">{rule.billing_increment_minutes} mins</td>
                    <td className="px-6 py-4 text-xs text-zinc-500">
                      {rule.effective_from || rule.effective_to
                        ? `${formatDate(rule.effective_from)} → ${formatDate(rule.effective_to)}`
                        : "Always effective"}
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge
                        label={rule.is_active ? "Active" : "Inactive"}
                        tone={rule.is_active ? "success" : "slate"}
                      />
                    </td>
                    <td className="px-6 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          setEditingRule(rule);
                          setRuleModalOpen(true);
                        }}
                        className="rounded-lg border border-[#E5E7EB] p-1.5 text-[#525252] hover:bg-zinc-100"
                        title="Edit pricing rule"
                      >
                        <Edit2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <SportModal
        open={sportModalOpen}
        editingSport={editingSport}
        isSubmitting={saveSportMutation.isPending}
        onClose={() => {
          setSportModalOpen(false);
          setEditingSport(null);
        }}
        onSave={async (payload) => {
          await saveSportMutation.mutateAsync(payload);
        }}
      />

      <PricingRuleModal
        open={ruleModalOpen}
        sports={sports}
        editingRule={editingRule}
        isSubmitting={saveRuleMutation.isPending}
        onClose={() => {
          setRuleModalOpen(false);
          setEditingRule(null);
        }}
        onSave={async (payload) => {
          await saveRuleMutation.mutateAsync(payload);
        }}
      />
    </div>
  );
}
