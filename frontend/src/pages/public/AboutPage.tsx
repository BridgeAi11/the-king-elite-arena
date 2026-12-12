import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Award, Compass, Dumbbell, Layers, Sparkles, Target, Trees, Trophy, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { CourtShowcaseVisual } from "../../components/CourtShowcaseVisual";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { publicService } from "../../services/publicService";

const HIGHLIGHTS = [
  { icon: Trophy, label: "4 Badminton Courts" },
  { icon: Award, label: "2 Pickleball Courts" },
  { icon: Users, label: "Separate Men & Women Facilities" },
  { icon: Sparkles, label: "Dedicated Kids Attention & Training" },
  { icon: Layers, label: "International-Standard Flooring" },
  { icon: Trees, label: "Green & Peaceful Environment" },
  { icon: Dumbbell, label: "Personal Training Available" },
];

export function AboutPage() {
  const { data: settings, isLoading } = useQuery({
    queryKey: ["public", "site-settings"],
    queryFn: publicService.getSiteSettings,
  });

  const mission = settings?.mission?.trim();
  const vision = settings?.vision?.trim();
  const description = settings?.about_description?.trim();

  return (
    <div className="bg-white text-[#171717]">
      <section className="border-b border-zinc-800 bg-[#0A0B0E] py-12 text-white sm:py-16">
        <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
          <div className="space-y-4 lg:col-span-6">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#D4AF37]">
              Club Overview
            </p>
            <h1 className="text-3xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
              ABOUT THE KING ELITE ARENA
            </h1>
            <p className="text-sm leading-relaxed text-zinc-300 sm:text-base">
              {description ||
                "Premium indoor Badminton and Pickleball sports arena welcoming men, women, kids, and families in a clean, peaceful environment."}
            </p>
          </div>
          <div className="lg:col-span-6">
            <CourtShowcaseVisual
              imageUrl={settings?.about_image_url}
              alt="Multi-sport court interior"
              sportType="Facility Arena"
              className="aspect-[16/10] w-full rounded-xl border border-zinc-800"
            />
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        {isLoading ? (
          <LoadingSkeleton variant="cards" rows={2} />
        ) : mission || vision ? (
          <div className="grid gap-6 border-b border-zinc-200 pb-10 md:grid-cols-2">
            {mission ? (
              <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-6">
                <div className="inline-flex rounded-lg bg-[#E52424] p-2 text-white">
                  <Target className="h-4 w-4" />
                </div>
                <h2 className="mt-3 text-lg font-extrabold text-[#171717]">Our Mission</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-[#4B5563]">{mission}</p>
              </div>
            ) : null}

            {vision ? (
              <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-6">
                <div className="inline-flex rounded-lg bg-[#0A0B0E] p-2 text-[#D4AF37]">
                  <Compass className="h-4 w-4" />
                </div>
                <h2 className="mt-3 text-lg font-extrabold text-[#171717]">Our Vision</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-[#4B5563]">{vision}</p>
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {HIGHLIGHTS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className="flex items-center gap-3 rounded-xl border border-zinc-200 bg-zinc-50 p-4"
              >
                <div className="rounded-lg bg-[#0A0B0E] p-2 text-[#D4AF37]">
                  <Icon className="h-4 w-4" />
                </div>
                <span className="text-sm font-semibold text-[#171717]">{item.label}</span>
              </div>
            );
          })}
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-4 rounded-2xl border border-zinc-800 bg-[#0A0B0E] p-6 text-white sm:flex-row sm:items-center sm:p-8">
          <div>
            <h2 className="text-xl font-extrabold uppercase tracking-tight">
              Ready to Step Onto the Court?
            </h2>
            <p className="mt-1 text-sm text-zinc-300">
              Explore our Badminton and Pickleball memberships or get in touch with our team.
            </p>
          </div>
          <div className="flex w-full flex-col gap-2.5 sm:w-auto sm:flex-row">
            <Link
              to="/memberships"
              className="inline-flex h-11 items-center justify-center rounded-lg bg-[#E52424] px-5 text-sm font-bold text-white hover:bg-red-700"
            >
              Explore Memberships
            </Link>
            <Link
              to="/contact"
              className="inline-flex h-11 items-center justify-center gap-1.5 rounded-lg border border-zinc-600 px-5 text-sm font-bold text-white hover:border-white"
            >
              Enquire Now
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
