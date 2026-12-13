import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Award,
  Clock,
  Dumbbell,
  ExternalLink,
  Layers,
  Mail,
  MapPin,
  MessageCircle,
  Phone,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trees,
  Trophy,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { CourtShowcaseVisual } from "../../components/CourtShowcaseVisual";
import { EmptyState } from "../../components/EmptyState";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";
import type { PublicMembershipPlan } from "../../types/website";
import { ARENA_MAPS_URL, formatCurrency } from "../../utils/format";

const ARENA_FEATURES = [
  { icon: Trophy, label: "4 Badminton Courts" },
  { icon: Award, label: "2 Pickleball Courts" },
  { icon: Users, label: "Separate Playing Facilities for Men and Women" },
  { icon: Sparkles, label: "Dedicated Attention & Facilities for Kids" },
  { icon: Layers, label: "International-Standard Flooring" },
  { icon: Trees, label: "Green and Peaceful Environment" },
  { icon: Dumbbell, label: "Personal Training" },
  { icon: ShieldCheck, label: "Seating Gallery with 150-Person Capacity" },
];

function formatWhatsAppUrl(rawPhone?: string | null): string | null {
  if (!rawPhone) return null;
  const digits = rawPhone.replace(/[^\d]/g, "");
  if (digits.length < 10) return null;
  const normalized = digits.length === 10 ? `91${digits}` : digits;
  return `https://wa.me/${normalized}?text=${encodeURIComponent(
    "Hello The King Elite Arena, I would like to enquire about court sessions / memberships."
  )}`;
}

function SimpleMembershipCard({ plan }: { plan: PublicMembershipPlan }) {
  const sportLabel = plan.sport_name || "Arena Sport";
  const enquiryTo = `/contact?sport=${encodeURIComponent(sportLabel)}&subject=${encodeURIComponent(
    `Membership Enquiry: ${plan.name}`
  )}`;

  return (
    <article className="flex h-full flex-col rounded-xl border border-zinc-200 bg-white p-6 shadow-sm transition hover:border-[#D4AF37]">
      <div className="flex items-center justify-between gap-2 text-xs font-bold uppercase tracking-wider">
        <span className="text-[#E52424]">{sportLabel}</span>
        <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[#4B5563]">
          {plan.validity_days} Days
        </span>
      </div>

      <h4 className="mt-3 text-lg font-extrabold text-[#171717]">{plan.name}</h4>

      <div className="mt-3 flex items-baseline gap-2 border-b border-zinc-100 pb-4">
        <span className="text-3xl font-extrabold tracking-tight text-[#171717]">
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
          <strong className="text-[#171717]">{Number(plan.included_hours)} Hours</strong>
        </p>
        <p>
          Grace Hours:{" "}
          <strong className="text-[#E52424]">+{Number(plan.grace_hours ?? 0)} Hours</strong>
        </p>
        <p>
          Total Available Hours:{" "}
          <strong className="text-[#171717]">
            {Number(plan.total_available_hours ?? plan.included_hours)} Hours
          </strong>
        </p>
      </div>

      <div className="mt-auto pt-5">
        <Link
          to={enquiryTo}
          className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#E52424] px-4 text-sm font-bold text-white transition hover:bg-red-700"
        >
          Enquire Now
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </article>
  );
}

export function HomePage() {
  const settingsQuery = useQuery({
    queryKey: ["public", "site-settings"],
    queryFn: publicService.getSiteSettings,
  });

  const sportsQuery = useQuery({
    queryKey: ["public", "sports"],
    queryFn: publicService.getSports,
  });

  const plansQuery = useQuery({
    queryKey: ["public", "membership-plans"],
    queryFn: () => publicService.getMembershipPlans(),
  });

  const settings = settingsQuery.data;
  const sports = (sportsQuery.data ?? []).filter((s) => s.is_active);
  const plans = (plansQuery.data ?? []).filter((p) => p.is_active);

  const heroImage = settings?.hero_image_urls?.[0]?.trim() || "/assets/hero-arena.jpg";

  const badmintonPlans = plans.filter((p) =>
    (p.sport_slug || p.sport_name || "").toLowerCase().includes("badminton")
  );
  const pickleballPlans = plans.filter((p) =>
    (p.sport_slug || p.sport_name || "").toLowerCase().includes("pickleball")
  );
  const otherPlans = plans.filter(
    (p) => !badmintonPlans.some((b) => b.id === p.id) && !pickleballPlans.some((pk) => pk.id === p.id)
  );

  const address = settings?.address?.trim() || "";
  const phone = settings?.phone?.trim() || "";
  const email = settings?.email?.trim() || "";
  const operatingHours = settings?.operating_hours?.trim() || "";
  const mapsUrl = settings?.google_maps_url?.trim() || ARENA_MAPS_URL;
  const whatsappUrl = formatWhatsAppUrl(phone);

  return (
    <div className="bg-white text-[#171717]">
      {/* B. Hero Section */}
      <section className="relative flex min-h-[420px] items-center overflow-hidden bg-[#0A0B0E] text-white sm:min-h-[480px] lg:min-h-[540px]">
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
          <div className="max-w-2xl space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#D4AF37]/40 bg-black/50 px-3.5 py-1 text-xs font-bold uppercase tracking-[0.18em] text-[#D4AF37]">
              Badminton &amp; Pickleball Arena
            </div>

            <h1 className="text-3xl font-extrabold uppercase tracking-tight text-white sm:text-5xl lg:text-6xl lg:leading-[1.06]">
              THE KING ELITE ARENA
            </h1>

            <p className="text-lg font-extrabold uppercase tracking-[0.14em] text-[#E52424] sm:text-2xl">
              PLAY. COMPETE. EXCEL.
            </p>

            <p className="max-w-xl text-base leading-relaxed text-zinc-200 sm:text-lg">
              Premium Badminton &amp; Pickleball facilities for players of all ages.
            </p>

            <div className="flex flex-col gap-3 pt-2 sm:flex-row sm:flex-wrap sm:items-center">
              <Link
                to="/memberships"
                className="inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-[#E52424] px-6 text-sm font-bold text-white transition hover:bg-red-700"
              >
                Explore Memberships
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/contact"
                className="inline-flex h-12 items-center justify-center rounded-lg border border-zinc-300 bg-white px-6 text-sm font-bold text-[#171717] transition hover:bg-zinc-100"
              >
                Contact Us
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* C. Sports Section — Two Clean Sports Cards */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-2 border-b border-zinc-200 pb-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-[#E52424]">Our Sports</p>
            <h2 className="mt-1 text-2xl font-extrabold uppercase tracking-tight text-[#171717] sm:text-3xl">
              Badminton &amp; Pickleball
            </h2>
          </div>
          <Link
            to="/sports"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#171717] hover:text-[#E52424]"
          >
            View All Sports
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-8">
          {sportsQuery.isLoading ? (
            <LoadingSkeleton variant="cards" rows={2} />
          ) : sportsQuery.isError ? (
            <EmptyState
              icon={RefreshCw}
              title="Unable to load sports information"
              description="Please check your connection and try again."
              action={
                <button
                  type="button"
                  onClick={() => sportsQuery.refetch()}
                  className="inline-flex h-10 items-center rounded-lg bg-[#E52424] px-4 text-xs font-bold text-white hover:bg-red-700"
                >
                  Retry
                </button>
              }
            />
          ) : sports.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="No sports currently published"
              description="Sports information will appear here once published by arena management."
            />
          ) : (
            <div className="grid gap-6 md:grid-cols-2">
              {sports.slice(0, 2).map((sport) => (
                <article
                  key={sport.id}
                  className="group flex flex-col overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm transition hover:border-[#D4AF37]"
                >
                  <CourtShowcaseVisual
                    imageUrl={sport.image_url}
                    alt={`${sport.name} courts at The King Elite Arena`}
                    sportType={sport.name}
                    className="aspect-[16/10] w-full"
                  />
                  <div className="flex flex-1 flex-col p-6">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-xl font-extrabold uppercase tracking-tight text-[#171717]">
                        {sport.name}
                      </h3>
                      <span className="h-1 w-10 rounded-full bg-[#E52424]" />
                    </div>
                    <p className="mt-2.5 text-sm leading-relaxed text-[#4B5563]">
                      {sport.description ||
                        `Indoor ${sport.name} courts welcoming beginners, regular players, and families.`}
                    </p>
                    <div className="mt-auto pt-5">
                      <Link
                        to={`/sports/${sport.slug}`}
                        className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#0A0B0E] px-5 text-sm font-bold text-white transition hover:bg-[#E52424] sm:w-auto"
                      >
                        Explore {sport.name}
                        <ArrowRight className="h-4 w-4" />
                      </Link>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* D. Facilities & Special Features */}
      <section className="border-y border-zinc-800 bg-[#0A0B0E] py-14 text-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-widest text-[#D4AF37]">
              Why The King Elite Arena
            </p>
            <h2 className="mt-1 text-2xl font-extrabold uppercase tracking-tight text-white sm:text-3xl">
              Facilities &amp; Special Features
            </h2>
          </div>

          <div className="mx-auto mt-8 grid w-full max-w-md grid-cols-1 gap-4 sm:max-w-none sm:grid-cols-2 lg:grid-cols-4">
            {ARENA_FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.label}
                  className="flex w-full flex-row items-center gap-3.5 rounded-xl border border-zinc-800 bg-[#111318] p-4 text-left sm:items-start"
                >
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[#D4AF37]/30 bg-[#E52424]/15 text-[#D4AF37]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <p className="min-w-0 flex-1 text-left text-sm font-semibold leading-snug text-zinc-100">
                    {feature.label}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* E. Membership Plans (Live API Data Only) */}
      <section className="border-b border-zinc-200 bg-zinc-50 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-[#E52424]">
                Memberships
              </p>
              <h2 className="mt-1 text-2xl font-extrabold uppercase tracking-tight text-[#171717] sm:text-3xl">
                Membership Plans
              </h2>
            </div>
            <Link
              to="/memberships"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#171717] hover:text-[#E52424]"
            >
              View All Memberships
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 space-y-10">
            {plansQuery.isLoading ? (
              <LoadingSkeleton variant="cards" rows={3} />
            ) : plansQuery.isError ? (
              <EmptyState
                icon={RefreshCw}
                title="Unable to load membership plans"
                description="Please check your connection and try again."
                action={
                  <button
                    type="button"
                    onClick={() => plansQuery.refetch()}
                    className="inline-flex h-10 items-center rounded-lg bg-[#E52424] px-4 text-xs font-bold text-white hover:bg-red-700"
                  >
                    Retry
                  </button>
                }
              />
            ) : plans.length === 0 ? (
              <EmptyState
                icon={Award}
                title="No active membership plans published"
                description="Active Badminton and Pickleball membership plans created by arena management will appear here automatically."
              />
            ) : (
              <>
                <div>
                  <h3 className="mb-4 border-b border-zinc-200 pb-2 text-sm font-extrabold uppercase tracking-wider text-[#171717]">
                    Badminton Memberships
                  </h3>
                  {badmintonPlans.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-6 text-sm text-[#4B5563]">
                      No active Badminton membership plans available right now.
                    </div>
                  ) : (
                    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                      {badmintonPlans.map((plan) => (
                        <SimpleMembershipCard key={plan.id} plan={plan} />
                      ))}
                    </div>
                  )}
                </div>

                <div>
                  <h3 className="mb-4 border-b border-zinc-200 pb-2 text-sm font-extrabold uppercase tracking-wider text-[#171717]">
                    Pickleball Memberships
                  </h3>
                  {pickleballPlans.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-6 text-sm text-[#4B5563]">
                      No active Pickleball membership plans available right now.
                    </div>
                  ) : (
                    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                      {pickleballPlans.map((plan) => (
                        <SimpleMembershipCard key={plan.id} plan={plan} />
                      ))}
                    </div>
                  )}
                </div>

                {otherPlans.length > 0 ? (
                  <div>
                    <h3 className="mb-4 border-b border-zinc-200 pb-2 text-sm font-extrabold uppercase tracking-wider text-[#171717]">
                      Other Memberships
                    </h3>
                    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                      {otherPlans.map((plan) => (
                        <SimpleMembershipCard key={plan.id} plan={plan} />
                      ))}
                    </div>
                  </div>
                ) : null}
              </>
            )}
          </div>
        </div>
      </section>

      {/* F. Location & Contact (Live CMS Data Only) */}
      <section className="bg-white py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 rounded-2xl border border-zinc-200 bg-zinc-50 p-6 sm:p-8 lg:grid-cols-12 lg:items-center">
            <div className="space-y-4 lg:col-span-7">
              <p className="text-xs font-bold uppercase tracking-widest text-[#E52424]">
                Visit The Arena
              </p>
              <h2 className="text-2xl font-extrabold uppercase tracking-tight text-[#171717] sm:text-3xl">
                Location &amp; Contact
              </h2>

              <div className="grid gap-3 pt-1 sm:grid-cols-2">
                {address ? (
                  <a
                    href={mapsUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-start gap-2.5 text-sm text-[#4B5563] transition hover:text-[#E52424]"
                  >
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <span className="underline decoration-zinc-300 underline-offset-4 group-hover:decoration-[#E52424]">
                      {address}
                    </span>
                  </a>
                ) : (
                  <a
                    href={mapsUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-start gap-2.5 text-sm font-semibold text-[#171717] transition hover:text-[#E52424]"
                  >
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <span className="underline decoration-zinc-300 underline-offset-4 group-hover:decoration-[#E52424]">
                      Find Us on Google Maps
                    </span>
                  </a>
                )}
                {phone ? (
                  <div className="flex items-start gap-2.5 text-sm text-[#4B5563]">
                    <Phone className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a href={`tel:${phone}`} className="font-semibold text-[#171717] hover:text-[#E52424]">
                      {phone}
                    </a>
                  </div>
                ) : null}
                {email ? (
                  <div className="flex items-start gap-2.5 text-sm text-[#4B5563]">
                    <Mail className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a href={`mailto:${email}`} className="break-all hover:text-[#E52424]">
                      {email}
                    </a>
                  </div>
                ) : null}
                {operatingHours ? (
                  <div className="flex items-start gap-2.5 text-sm text-[#4B5563]">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <span>{operatingHours}</span>
                  </div>
                ) : null}
              </div>

              {!address && !phone && !email && !operatingHours ? (
                <p className="text-sm text-[#4B5563]">
                  Reach our front desk team directly via our enquiry form or WhatsApp desk for
                  court availability, coaching, and membership details.
                </p>
              ) : null}
            </div>

            <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap lg:col-span-5 lg:justify-end">
              <a
                href={mapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-11 items-center justify-center gap-2 rounded-lg border border-zinc-300 bg-white px-5 text-sm font-bold text-[#171717] transition hover:border-[#171717]"
              >
                <MapPin className="h-4 w-4 text-[#E52424]" />
                Get Directions
                <ExternalLink className="h-3.5 w-3.5" />
              </a>

              {whatsappUrl ? (
                <a
                  href={whatsappUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-[#0A0B0E] px-5 text-sm font-bold text-white transition hover:bg-zinc-800"
                >
                  <MessageCircle className="h-4 w-4 text-[#D4AF37]" />
                  WhatsApp Enquiry
                </a>
              ) : null}

              <Link
                to="/contact"
                className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-[#E52424] px-5 text-sm font-bold text-white transition hover:bg-red-700"
              >
                Enquire Now
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
