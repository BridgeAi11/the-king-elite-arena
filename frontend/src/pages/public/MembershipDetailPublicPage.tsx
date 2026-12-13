import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Award, Calendar, Clock } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { EmptyState } from "../../components/EmptyState";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";
import { formatCurrency } from "../../utils/format";

export function MembershipDetailPublicPage() {
  const { id } = useParams<{ id: string }>();

  const { data: plan, isLoading, isError } = useQuery({
    queryKey: ["public", "membership-plan", id],
    queryFn: () => publicService.getMembershipPlanDetail(id!),
    enabled: Boolean(id),
  });

  const sportLabel = plan?.sport_name || "Arena Sport";
  const enquiryTo = plan
    ? `/contact?sport=${encodeURIComponent(sportLabel)}&subject=${encodeURIComponent(
        `Membership Enquiry: ${plan.name}`
      )}`
    : "/contact";

  return (
    <div className="bg-zinc-50 py-10 sm:py-14">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <Link
          to="/memberships"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#4B5563] hover:text-[#E52424]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Membership Plans
        </Link>

        <div className="mt-6">
          {isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : isError || !plan ? (
            <EmptyState
              icon={Award}
              title="Membership plan not available"
              description="This membership plan may have been retired or hidden from public listings."
              action={
                <Link
                  to="/memberships"
                  className="rounded-lg bg-[#0A0B0E] px-4 py-2 text-sm font-bold text-white"
                >
                  Browse Active Plans
                </Link>
              }
            />
          ) : (
            <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-sm">
              <div className="bg-[#0A0B0E] p-6 text-white sm:p-8">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <span className="inline-flex rounded-full border border-[#D4AF37]/40 bg-[#E52424]/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-[#D4AF37]">
                      {sportLabel}
                    </span>
                    <h1 className="mt-3 text-2xl font-extrabold uppercase tracking-tight sm:text-3xl">
                      {plan.name}
                    </h1>
                  </div>
                  <div className="text-left sm:text-right">
                    <span className="text-xs uppercase tracking-wider text-zinc-400">
                      Membership Price
                    </span>
                    <p className="text-3xl font-extrabold text-[#E52424]">
                      {formatCurrency(plan.price)}
                    </p>
                  </div>
                </div>
              </div>

              <div className="p-6 sm:p-8">
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase text-zinc-500">
                      <Calendar className="h-4 w-4 text-[#E52424]" />
                      Validity
                    </div>
                    <p className="mt-2 text-lg font-extrabold text-[#171717]">
                      {plan.validity_days} Days
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase text-zinc-500">
                      <Clock className="h-4 w-4 text-[#E52424]" />
                      Actual Hours
                    </div>
                    <p className="mt-2 text-lg font-extrabold text-[#171717]">
                      {Number(plan.included_hours)} Hours
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase text-zinc-500">
                      <Clock className="h-4 w-4 text-[#D4AF37]" />
                      Grace Hours
                    </div>
                    <p className="mt-2 text-lg font-extrabold text-[#E52424]">
                      +{Number(plan.grace_hours ?? 0)} Hours
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase text-zinc-500">
                      <Clock className="h-4 w-4 text-emerald-600" />
                      Total Available
                    </div>
                    <p className="mt-2 text-lg font-extrabold text-[#171717]">
                      {Number(plan.total_available_hours ?? plan.included_hours)} Hours
                    </p>
                  </div>
                </div>

                <div className="mt-8 flex flex-col items-start justify-between gap-4 border-t border-zinc-200 pt-6 sm:flex-row sm:items-center">
                  <p className="text-xs text-[#4B5563]">
                    Enrolments are handled at the Arena Front Desk. Send an enquiry and our team will
                    assist you.
                  </p>
                  <Link
                    to={enquiryTo}
                    className="inline-flex h-11 w-full shrink-0 items-center justify-center gap-2 rounded-lg bg-[#E52424] px-5 text-sm font-bold text-white transition hover:bg-red-700 sm:w-auto"
                  >
                    Enquire Now
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
