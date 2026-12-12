import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Award, CheckCircle2, RefreshCw } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { CourtShowcaseVisual } from "../../components/CourtShowcaseVisual";
import { EmptyState } from "../../components/EmptyState";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";
import { formatCurrency } from "../../utils/format";

export function SportsPage() {
  const { slug } = useParams<{ slug?: string }>();

  const settingsQuery = useQuery({
    queryKey: ["public", "site-settings"],
    queryFn: publicService.getSiteSettings,
    staleTime: 60_000,
  });

  const sportsQuery = useQuery({
    queryKey: ["public", "sports"],
    queryFn: publicService.getSports,
  });

  const heroImage =
    settingsQuery.data?.hero_image_urls?.[0]?.trim() || "/assets/hero-arena.jpg";
  const allSports = (sportsQuery.data ?? []).filter((s) => s.is_active);
  const activeSports = slug ? allSports.filter((s) => s.slug === slug) : allSports;

  const notFoundSlug = Boolean(slug && !sportsQuery.isLoading && activeSports.length === 0);

  return (
    <div className="bg-white pb-16">
      {/* Header Banner Matching Homepage Hero Proportions */}
      <section className="relative flex min-h-[420px] w-full items-center overflow-hidden bg-[#0A0B0E] text-white sm:min-h-[480px] lg:min-h-[540px]">
        <img
          src={heroImage}
          alt="Badminton and Pickleball courts inside The King Elite Arena"
          className="absolute inset-0 h-full w-full object-cover object-center"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(90deg, rgba(10, 11, 14, 0.90) 0%, rgba(10, 11, 14, 0.72) 55%, rgba(10, 11, 14, 0.45) 100%)",
          }}
          aria-hidden="true"
        />

        <div className="relative mx-auto w-full max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8 lg:py-28">
          <div className="max-w-2xl">
            <p className="mb-4 text-xs font-bold uppercase tracking-[0.2em] text-[#D4AF37]">
              Official Arena Sports
            </p>
            <h1 className="mb-4 text-3xl font-extrabold uppercase tracking-tight text-white sm:text-5xl lg:text-6xl lg:leading-[1.06]">
              {slug && activeSports[0] ? activeSports[0].name : "Badminton & Pickleball"}
            </h1>
            <p className="mb-7 max-w-[720px] text-base leading-relaxed text-zinc-200 sm:text-lg">
              {slug && activeSports[0]?.description
                ? activeSports[0].description
                : "Explore our indoor Badminton and Pickleball courts, hourly walk-in options, and sport-specific membership plans."}
            </p>

            {allSports.length > 0 ? (
              <div className="flex flex-wrap items-center gap-3">
                <Link
                  to="/sports"
                  className={`inline-flex h-10 shrink-0 items-center rounded-lg px-4 text-xs font-bold transition sm:h-11 sm:px-5 sm:text-sm ${
                    !slug
                      ? "bg-[#E52424] text-white"
                      : "bg-white text-[#171717] hover:bg-zinc-100"
                  }`}
                >
                  All Sports
                </Link>
                {allSports.map((sport) => (
                  <Link
                    key={sport.id}
                    to={`/sports/${sport.slug}`}
                    className={`inline-flex h-10 shrink-0 items-center rounded-lg px-4 text-xs font-bold transition sm:h-11 sm:px-5 sm:text-sm ${
                      slug === sport.slug
                        ? "bg-[#E52424] text-white"
                        : "bg-white text-[#171717] hover:bg-zinc-100"
                    }`}
                  >
                    {sport.name}
                  </Link>
                ))}
              </div>
            ) : null}
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 pt-10 sm:px-6 lg:px-8">
        {sportsQuery.isLoading ? (
          <LoadingSkeleton variant="cards" rows={2} />
        ) : sportsQuery.isError ? (
          <EmptyState
            icon={RefreshCw}
            title="Could not load sports details"
            description="Unable to reach the arena sports service right now."
            action={
              <button
                type="button"
                onClick={() => sportsQuery.refetch()}
                className="rounded-lg bg-[#E52424] px-4 py-2 text-sm font-bold text-white"
              >
                Retry
              </button>
            }
          />
        ) : notFoundSlug ? (
          <EmptyState
            icon={Award}
            title="Sport page not found"
            description="This sport is either unavailable or not currently published."
            action={
              <Link
                to="/sports"
                className="rounded-lg bg-[#0A0B0E] px-4 py-2 text-sm font-bold text-white"
              >
                View All Sports
              </Link>
            }
          />
        ) : activeSports.length === 0 ? (
          <EmptyState
            icon={Award}
            title="No sports currently published"
            description="Sports details will appear once published by arena management."
          />
        ) : (
          <div className="space-y-12">
            {activeSports.map((sport) => {
              const hasHourlyRate = Number(sport.hourly_rate) > 0;
              const enquiryTo = `/contact?sport=${encodeURIComponent(sport.name)}`;

              return (
                <section
                  key={sport.id}
                  className="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-sm"
                >
                  <div className="grid lg:grid-cols-12">
                    <div className="lg:col-span-5">
                      <CourtShowcaseVisual
                        imageUrl={sport.image_url}
                        alt={`${sport.name} courts at The King Elite Arena`}
                        sportType={sport.name}
                        className="h-64 w-full sm:h-72 lg:h-full lg:min-h-[340px]"
                      />
                    </div>

                    <div className="flex flex-col justify-between p-6 sm:p-8 lg:col-span-7">
                      <div>
                        <div className="flex flex-wrap items-start justify-between gap-4">
                          <h2 className="text-2xl font-extrabold uppercase tracking-tight text-[#171717] sm:text-3xl">
                            {sport.name}
                          </h2>

                          {hasHourlyRate ? (
                            <div className="rounded-xl border border-zinc-800 bg-[#0A0B0E] px-4 py-3 text-left sm:text-right">
                              <span className="block text-[10px] font-bold uppercase tracking-wider text-[#D4AF37]">
                                Hourly Rate
                              </span>
                              <span className="text-2xl font-extrabold text-white">
                                {formatCurrency(sport.hourly_rate)}
                                <span className="text-xs font-medium text-zinc-400"> / hr</span>
                              </span>
                            </div>
                          ) : null}
                        </div>

                        <p className="mt-3 text-sm leading-relaxed text-[#4B5563] sm:text-base">
                          {sport.description ||
                            `Indoor ${sport.name} courts for casual sessions, practice, and club access.`}
                        </p>

                        {sport.highlights?.length ? (
                          <ul className="mt-5 grid gap-2 sm:grid-cols-2">
                            {sport.highlights.map((item, idx) => (
                              <li
                                key={idx}
                                className="flex items-start gap-2 text-sm text-[#4B5563]"
                              >
                                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                                <span>{item}</span>
                              </li>
                            ))}
                          </ul>
                        ) : null}
                      </div>

                      <div className="mt-7 flex flex-col gap-3 border-t border-zinc-200 pt-5 sm:flex-row sm:items-center sm:justify-between">
                        <span className="text-xs font-medium text-[#4B5563]">
                          Walk-in &amp; front-desk assistance available
                        </span>

                        <div className="flex flex-col gap-2.5 sm:flex-row">
                          <Link
                            to={enquiryTo}
                            className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-[#E52424] px-5 text-sm font-bold text-white transition hover:bg-red-700"
                          >
                            Enquire Now
                            <ArrowRight className="h-4 w-4" />
                          </Link>
                          <Link
                            to="/memberships"
                            className="inline-flex h-11 items-center justify-center rounded-lg border border-zinc-300 px-4 text-sm font-bold text-[#171717] transition hover:bg-zinc-50"
                          >
                            All Memberships
                          </Link>
                        </div>
                      </div>
                    </div>
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
