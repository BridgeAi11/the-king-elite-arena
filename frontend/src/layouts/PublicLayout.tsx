import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Clock, ExternalLink, Mail, MapPin, Menu, Phone, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { BrandLogo } from "../components/BrandLogo";
import { publicService } from "../services/publicService";
import { ARENA_MAPS_URL } from "../utils/format";

const PUBLIC_NAV = [
  { label: "Home", to: "/", end: true },
  { label: "About", to: "/about" },
  { label: "Sports", to: "/sports" },
  { label: "Memberships", to: "/memberships" },
  { label: "Contact", to: "/contact" },
];

export function PublicLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname, location.search]);

  const { data: settings } = useQuery({
    queryKey: ["public", "site-settings"],
    queryFn: publicService.getSiteSettings,
    staleTime: 60_000,
  });

  const socialEntries = Object.entries(settings?.social_links ?? {}).filter(([, url]) =>
    Boolean(url?.trim())
  );

  const address = settings?.address?.trim();
  const phone = settings?.phone?.trim();
  const email = settings?.email?.trim();
  const hours = settings?.operating_hours?.trim();
  const mapsUrl = settings?.google_maps_url?.trim() || ARENA_MAPS_URL;

  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-white text-[#171717]">
      {/* Customer-Facing Public Header (No Admin/Staff Login Links) */}
      <header className="sticky top-0 z-40 border-b border-zinc-800 bg-[#0A0B0E] text-white">
        <div className="mx-auto flex min-h-[72px] max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:min-h-[82px] sm:px-6 sm:py-3.5 lg:px-8 lg:py-4">
          <Link to="/" className="min-w-0 shrink-0 focus:outline-none">
            <BrandLogo
              variant="full"
              theme="dark"
              size="sm"
              logoUrl={settings?.logo_url}
              subtitle="Badminton & Pickleball"
            />
          </Link>

          <div className="hidden items-center gap-7 lg:flex">
            <nav className="flex items-center gap-6" aria-label="Primary website navigation">
              {PUBLIC_NAV.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `relative py-2 text-sm font-semibold tracking-wide transition-colors ${
                      isActive ? "text-[#E52424]" : "text-zinc-200 hover:text-white"
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span>{item.label}</span>
                      {isActive ? (
                        <span className="absolute inset-x-0 bottom-0 h-0.5 bg-[#E52424]" />
                      ) : null}
                    </>
                  )}
                </NavLink>
              ))}
            </nav>

            <Link
              to="/contact"
              className="inline-flex h-10 shrink-0 items-center gap-2 rounded-lg bg-[#E52424] px-4 text-sm font-bold text-white transition hover:bg-red-700"
            >
              Enquire Now
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="flex items-center gap-2 lg:hidden">
            <Link
              to="/contact"
              className="hidden h-9 items-center rounded-lg bg-[#E52424] px-3 text-xs font-bold text-white transition hover:bg-red-700 sm:inline-flex"
            >
              Enquire Now
            </Link>
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
              className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-zinc-700 bg-zinc-900 text-white hover:bg-zinc-800"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileOpen ? (
          <div className="border-t border-zinc-800 bg-[#0A0B0E] px-4 pb-5 pt-3 lg:hidden">
            <nav className="flex flex-col divide-y divide-zinc-800" aria-label="Mobile menu">
              {PUBLIC_NAV.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `py-3 text-sm font-semibold ${
                      isActive ? "text-[#E52424]" : "text-zinc-200 hover:text-white"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <Link
              to="/contact"
              className="mt-4 flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#E52424] px-4 text-sm font-bold text-white transition hover:bg-red-700"
            >
              Enquire Now
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : null}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      {/* Minimal Black / Red / Gold Public Footer */}
      <footer className="border-t border-zinc-800 bg-[#0A0B0E] text-zinc-300">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-12">
            {/* Brand */}
            <div className="space-y-3 lg:col-span-4">
              <BrandLogo
                variant="full"
                theme="dark"
                size="sm"
                logoUrl={settings?.logo_url}
                subtitle="Badminton & Pickleball"
              />
              <p className="max-w-sm text-sm leading-relaxed text-zinc-400">
                {settings?.hero_subheading?.trim() ||
                  "Premium Badminton & Pickleball facilities for players of all ages."}
              </p>
              {socialEntries.length > 0 ? (
                <div className="flex flex-wrap gap-2 pt-1">
                  {socialEntries.map(([name, url]) => (
                    <a
                      key={name}
                      href={url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-md border border-zinc-700 px-3 py-1.5 text-xs font-semibold capitalize text-zinc-200 transition hover:border-[#D4AF37] hover:text-[#D4AF37]"
                    >
                      {name}
                    </a>
                  ))}
                </div>
              ) : null}
            </div>

            {/* Quick Links */}
            <div className="lg:col-span-2">
              <h3 className="text-xs font-bold uppercase tracking-widest text-[#D4AF37]">
                Quick Links
              </h3>
              <ul className="mt-3 space-y-2 text-sm">
                {PUBLIC_NAV.map((item) => (
                  <li key={item.to}>
                    <Link to={item.to} className="text-zinc-300 transition hover:text-[#E52424]">
                      {item.label}
                    </Link>
                  </li>
                ))}
                <li>
                  <Link to="/facilities" className="text-zinc-300 transition hover:text-[#E52424]">
                    Facilities
                  </Link>
                </li>
              </ul>
            </div>

            {/* Sports */}
            <div className="lg:col-span-2">
              <h3 className="text-xs font-bold uppercase tracking-widest text-[#D4AF37]">
                Sports
              </h3>
              <ul className="mt-3 space-y-2 text-sm">
                <li>
                  <Link
                    to="/sports/badminton"
                    className="text-zinc-300 transition hover:text-[#E52424]"
                  >
                    Badminton
                  </Link>
                </li>
                <li>
                  <Link
                    to="/sports/pickleball"
                    className="text-zinc-300 transition hover:text-[#E52424]"
                  >
                    Pickleball
                  </Link>
                </li>
                <li>
                  <Link to="/memberships" className="text-zinc-300 transition hover:text-[#E52424]">
                    Membership Plans
                  </Link>
                </li>
              </ul>
            </div>

            {/* Contact & Location */}
            <div className="lg:col-span-4">
              <h3 className="text-xs font-bold uppercase tracking-widest text-[#D4AF37]">
                Contact &amp; Location
              </h3>
              <ul className="mt-3 space-y-2.5 text-sm text-zinc-300">
                {address ? (
                  <li className="flex items-start gap-2.5">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a
                      href={mapsUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="transition hover:text-[#D4AF37] hover:underline"
                    >
                      {address}
                    </a>
                  </li>
                ) : (
                  <li className="flex items-start gap-2.5">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a
                      href={mapsUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="transition hover:text-[#D4AF37] hover:underline"
                    >
                      Find Us on Google Maps
                    </a>
                  </li>
                )}
                {phone ? (
                  <li className="flex items-start gap-2.5">
                    <Phone className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a href={`tel:${phone}`} className="hover:text-white">
                      {phone}
                    </a>
                  </li>
                ) : null}
                {email ? (
                  <li className="flex items-start gap-2.5">
                    <Mail className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <a href={`mailto:${email}`} className="break-all hover:text-white">
                      {email}
                    </a>
                  </li>
                ) : null}
                {hours ? (
                  <li className="flex items-start gap-2.5">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-[#E52424]" />
                    <span>{hours}</span>
                  </li>
                ) : null}
              </ul>

              <a
                href={mapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#D4AF37] hover:underline"
              >
                Get Directions
                <ExternalLink className="h-3.5 w-3.5" />
              </a>

              {!address && !phone && !email && !hours ? (
                <p className="mt-3 text-sm text-zinc-400">
                  Have questions about memberships or courts?{" "}
                  <Link to="/contact" className="font-semibold text-[#E52424] hover:underline">
                    Send an enquiry
                  </Link>
                  .
                </p>
              ) : null}
            </div>
          </div>

          <div className="mt-10 flex flex-col items-center justify-between gap-3 border-t border-zinc-800 pt-6 text-xs text-zinc-400 sm:flex-row">
            <p>
              &copy; {new Date().getFullYear()} {settings?.business_name || "The King Elite Arena"}.
              All rights reserved.
            </p>
            <p>Badminton &amp; Pickleball Sports Arena</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
