import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Building2, CheckCircle2, Clock, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import { CourtShowcaseVisual } from "../../components/CourtShowcaseVisual";
import { EmptyState } from "../../components/EmptyState";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";

export function FacilitiesPage() {
  const { data: facilities = [], isLoading, isError, refetch } = useQuery({
    queryKey: ["public", "facilities"],
    queryFn: publicService.getFacilities,
  });

  return (
    <div className="bg-zinc-50 pb-16">
      <section className="border-b border-zinc-800 bg-[#0A0B0E] py-12 text-white sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D4AF37]">
            Arena Infrastructure
          </p>
          <h1 className="mt-2 text-3xl font-extrabold uppercase tracking-tight sm:text-4xl">
            Courts &amp; Facilities
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-zinc-300 sm:text-base">
            4 Badminton courts, 2 Pickleball courts, international-standard flooring, separate women
            and kids zones, personal training, and a 150-person seating gallery.
          </p>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 pt-10 sm:px-6 lg:px-8">
        {isLoading ? (
          <LoadingSkeleton variant="cards" rows={2} />
        ) : isError ? (
          <EmptyState
            icon={Building2}
            title="Unable to load facilities"
            description="Could not fetch facility descriptions right now."
            action={
              <button
                type="button"
                onClick={() => refetch()}
                className="rounded-lg bg-[#E52424] px-4 py-2 text-sm font-bold text-white"
              >
                Retry
              </button>
            }
          />
        ) : facilities.length === 0 ? (
          <EmptyState
            icon={Building2}
            title="No facilities currently published"
            description="Facility and court showcase details will appear once published by arena management."
          />
        ) : (
          <div className="grid gap-8 md:grid-cols-2">
            {facilities.map((facility) => (
              <article
                key={facility.id}
                className="flex flex-col overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm"
              >
                <CourtShowcaseVisual
                  imageUrl={facility.image_urls?.[0]}
                  alt={facility.name}
                  sportType={facility.sport_type}
                  className="aspect-[16/10] w-full"
                />

                <div className="flex flex-1 flex-col p-6">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full bg-red-50 px-3 py-1 text-xs font-bold uppercase tracking-wide text-[#E52424]">
                      {facility.sport_type}
                    </span>
                    {facility.court_count !== null && facility.court_count !== undefined ? (
                      <span className="text-xs font-semibold text-[#4B5563]">
                        {facility.court_count} Courts
                      </span>
                    ) : null}
                  </div>

                  <h2 className="mt-3 text-xl font-extrabold text-[#171717]">{facility.name}</h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#4B5563]">
                    {facility.description}
                  </p>

                  {facility.amenities?.length ? (
                    <ul className="mt-5 grid gap-2 sm:grid-cols-2">
                      {facility.amenities.map((amenity, idx) => (
                        <li key={idx} className="flex items-start gap-2 text-sm text-[#4B5563]">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                          <span>{amenity}</span>
                        </li>
                      ))}
                    </ul>
                  ) : null}

                  <div className="mt-auto space-y-2 border-t border-zinc-100 pt-4 text-xs text-[#4B5563]">
                    {facility.operating_hours ? (
                      <p className="flex items-start gap-2">
                        <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E52424]" />
                        <span>{facility.operating_hours}</span>
                      </p>
                    ) : null}
                    {facility.location_note ? (
                      <p className="flex items-start gap-2">
                        <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#E52424]" />
                        <span>{facility.location_note}</span>
                      </p>
                    ) : null}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}

        <div className="mt-10 flex flex-col items-start justify-between gap-4 rounded-2xl border border-zinc-800 bg-[#0A0B0E] p-6 text-white sm:flex-row sm:items-center sm:p-8">
          <div>
            <h2 className="text-xl font-extrabold uppercase tracking-tight">
              Plan Your Visit
            </h2>
            <p className="mt-1 text-sm text-zinc-300">
              Reach out for walk-in timings, coaching sessions, or club memberships.
            </p>
          </div>
          <Link
            to="/contact"
            className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#E52424] px-5 text-sm font-bold text-white hover:bg-red-700 sm:w-auto"
          >
            Enquire Now
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </div>
  );
}
