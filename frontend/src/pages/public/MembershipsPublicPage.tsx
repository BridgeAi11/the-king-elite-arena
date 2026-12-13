import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Award, RefreshCw } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState } from "../../components/EmptyState";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";
import { formatCurrency } from "../../utils/format";

export function MembershipsPublicPage() {
  const [selectedSportId, setSelectedSportId] = useState<string>("");

  const sportsQuery = useQuery({
    queryKey: ["public", "sports"],
    queryFn: publicService.getSports,
  });

  const plansQuery = useQuery({
    queryKey: ["public", "membership-plans", selectedSportId],
    queryFn: () => publicService.getMembershipPlans(selectedSportId || undefined),
  });

  const sports = (sportsQuery.data ?? []).filter((s) => s.is_active);
  const plans = (plansQuery.data ?? []).filter((p) => p.is_active);

  return (
    <div className="bg-zinc-50 pb-16">
      <section className="border-b border-zinc-800 bg-[#0A0B0E] py-12 text-white sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D4AF37]">
            The King Elite Arena
          </p>
          <h1 className="mt-2 text-3xl font-extrabold uppercase tracking-tight sm:text-4xl">
            Membership Plans
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-zinc-300 sm:text-base">
            Explore active Badminton and Pickleball membership plans available at our front desk.
          </p>

          {sports.length > 0 ? (
            <div className="mt-6 flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => setSelectedSportId("")}
                className={`h-10 rounded-lg px-4 text-xs font-bold transition ${
                  !selectedSportId
                    ? "bg-[#E52424] text-white"
                    : "border border-zinc-700 bg-[#111318] text-zinc-200 hover:border-[#D4AF37]"
                }`}
              >
                All Sports
              </button>
              {sports.map((sport) => (
                <button
                  key={sport.id}
                  type="button"
                  onClick={() => setSelectedSportId(sport.id)}
                  className={`h-10 rounded-lg px-4 text-xs font-bold transition ${
                    selectedSportId === sport.id
                      ? "bg-[#E52424] text-white"
                      : "border border-zinc-700 bg-[#111318] text-zinc-200 hover:border-[#D4AF37]"
                  }`}
                >
                  {sport.name}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 pt-10 sm:px-6 lg:px-8">
        {plansQuery.isLoading ? (
          <LoadingSkeleton variant="cards" rows={3} />
        ) : plansQuery.isError ? (
          <EmptyState
            icon={RefreshCw}
            title="Unable to load membership plans"
            description="Please retry to fetch the latest plans from the server."
            action={
              <button
                type="button"
                onClick={() => plansQuery.refetch()}
                className="rounded-lg bg-[#E52424] px-4 py-2 text-sm font-bold text-white"
              >
                Retry
              </button>
            }
          />
        ) : plans.length === 0 ? (
          <EmptyState
            icon={Award}
            title="No membership plans currently available"
            description="No active plans match this filter right now. Contact our front desk for assistance."
          />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {plans.map((plan) => {
              const sportLabel = plan.sport_name || "Sport Plan";
              const enquiryTo = `/contact?sport=${encodeURIComponent(
                sportLabel
              )}&subject=${encodeURIComponent(`Membership Enquiry: ${plan.name}`)}`;

              return (
                <article
                  key={plan.id}
                  className="flex flex-col justify-between rounded-xl border border-zinc-200 bg-white p-6 shadow-sm transition hover:border-[#D4AF37]"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full bg-red-50 px-3 py-1 text-xs font-bold uppercase tracking-wide text-[#E52424]">
                        {sportLabel}
                      </span>
                      <span className="text-xs font-semibold text-[#4B5563]">
                        {plan.validity_days} Days Validity
                      </span>
                    </div>

                    <h2 className="mt-4 text-xl font-extrabold text-[#171717]">{plan.name}</h2>

                    <div className="mt-3 flex items-baseline gap-2 border-b border-zinc-100 pb-4">
                      <span className="text-3xl font-extrabold text-[#171717]">
                        {formatCurrency(plan.price)}
                      </span>
                      <span className="text-xs font-semibold text-[#4B5563]">
                        / {Number(plan.total_available_hours ?? plan.included_hours)} Total Hours
                      </span>
                    </div>

                    <div className="mt-4 space-y-1.5 text-sm text-[#4B5563]">
                      <p>
                        Validity: <strong className="text-[#171717]">{plan.validity_days} Days</strong>
                      </p>
                      <p>
                        Actual Membership Hours:{" "}
                        <strong className="text-[#171717]">
                          {Number(plan.included_hours)} Hours
                        </strong>
                      </p>
                      <p>
                        Grace Hours:{" "}
                        <strong className="text-[#E52424]">
                          +{Number(plan.grace_hours ?? 0)} Hours
                        </strong>
                      </p>
                      <p>
                        Total Available Hours:{" "}
                        <strong className="text-[#171717]">
                          {Number(plan.total_available_hours ?? plan.included_hours)} Hours
                        </strong>
                      </p>
                    </div>
                  </div>

                  <div className="mt-6 flex flex-col gap-2 border-t border-zinc-100 pt-4">
                    <Link
                      to={enquiryTo}
                      className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#E52424] px-4 text-sm font-bold text-white transition hover:bg-red-700"
                    >
                      Enquire Now
                      <ArrowRight className="h-4 w-4" />
                    </Link>
                    <Link
                      to={`/memberships/${plan.id}`}
                      className="flex h-9 w-full items-center justify-center rounded-lg border border-zinc-200 px-3 text-xs font-semibold text-[#4B5563] hover:bg-zinc-50 hover:text-[#171717]"
                    >
                      Plan Summary
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
