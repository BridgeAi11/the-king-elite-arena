import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, Clock, ExternalLink, Mail, MapPin, MessageCircle, Phone, Send } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { publicService } from "../../services/publicService";
import { ARENA_MAPS_URL, extractApiError } from "../../utils/format";

function formatWhatsAppUrl(rawPhone?: string | null): string | null {
  if (!rawPhone) return null;
  const digits = rawPhone.replace(/[^\d]/g, "");
  if (digits.length < 10) return null;
  const normalized = digits.length === 10 ? `91${digits}` : digits;
  return `https://wa.me/${normalized}?text=${encodeURIComponent(
    "Hello The King Elite Arena, I would like to enquire about court sessions / memberships."
  )}`;
}

export function ContactPage() {
  const [searchParams] = useSearchParams();
  const { data: settings } = useQuery({
    queryKey: ["public", "site-settings"],
    queryFn: publicService.getSiteSettings,
  });

  const [fullName, setFullName] = useState("");
  const [mobileNumber, setMobileNumber] = useState("");
  const [email, setEmail] = useState("");
  const [sportInterest, setSportInterest] = useState(() => searchParams.get("sport") || "");
  const [subject, setSubject] = useState(() => searchParams.get("subject") || "");
  const [message, setMessage] = useState("");
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => {
    const paramSport = searchParams.get("sport");
    const paramSubject = searchParams.get("subject");
    if (paramSport) setSportInterest(paramSport);
    if (paramSubject) setSubject(paramSubject);
  }, [searchParams]);

  const enquiryMutation = useMutation({
    mutationFn: publicService.submitEnquiry,
    onSuccess: () => {
      setSubmitted(true);
      setFullName("");
      setMobileNumber("");
      setEmail("");
      setSportInterest("");
      setSubject("");
      setMessage("");
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setSubmitted(false);
    enquiryMutation.mutate({
      full_name: fullName.trim(),
      mobile_number: mobileNumber.trim(),
      email: email.trim() || undefined,
      sport_interest: sportInterest || undefined,
      subject: subject.trim(),
      message: message.trim(),
    });
  };

  const mapsUrl = settings?.google_maps_url?.trim() || ARENA_MAPS_URL;
  const whatsappUrl = formatWhatsAppUrl(settings?.phone);
  const rawEntries: Array<{
    icon: typeof MapPin;
    label: string;
    value?: string;
    breakAll?: boolean;
    isAddress?: boolean;
  }> = [
    { icon: MapPin, label: "Arena Address", value: settings?.address?.trim(), isAddress: true },
    { icon: Phone, label: "Phone", value: settings?.phone?.trim() },
    { icon: Mail, label: "Email", value: settings?.email?.trim(), breakAll: true },
    { icon: Clock, label: "Operating Hours", value: settings?.operating_hours?.trim() },
  ];
  const contactEntries = rawEntries.filter(
    (
      entry
    ): entry is {
      icon: typeof MapPin;
      label: string;
      value: string;
      breakAll?: boolean;
      isAddress?: boolean;
    } => Boolean(entry.value)
  );

  return (
    <div className="bg-zinc-50 pb-14">
      <section className="flex items-center border-b border-zinc-800 bg-[#0A0B0E] py-12 text-white sm:py-16">
        <div className="mx-auto w-full max-w-7xl px-4 text-left sm:px-6 lg:px-8">
          <h1 className="text-3xl font-extrabold uppercase tracking-tight text-white sm:text-4xl">
            LOCATION &amp; CONTACT
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-zinc-300 sm:text-base">
            Send questions regarding courts, coaching, or memberships to The King Elite Arena team.
          </p>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 pt-8 sm:px-6 lg:px-8">
        <div className="grid gap-8 lg:grid-cols-12">
          {/* Facility Contact Card */}
          <div className="lg:col-span-5">
            <div className="rounded-xl border border-zinc-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-extrabold text-[#171717]">Visit Our Arena</h2>
              <p className="mt-0.5 text-xs font-medium text-[#4B5563]">
                Front Desk &amp; Location Details
              </p>

              {contactEntries.length > 0 ? (
                <dl className="mt-5 space-y-4 text-sm">
                  {contactEntries.map((item) => {
                    const Icon = item.icon;
                    return (
                      <div key={item.label} className="flex items-start gap-3">
                        <div className="rounded-lg bg-red-50 p-2 text-[#E52424]">
                          <Icon className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <dt className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                            {item.label}
                          </dt>
                          <dd
                            className={`mt-0.5 text-[#171717] ${
                              item.breakAll ? "break-all" : ""
                            }`}
                          >
                            {item.isAddress ? (
                              <a
                                href={mapsUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="underline decoration-zinc-300 underline-offset-4 transition hover:text-[#E52424] hover:decoration-[#E52424]"
                              >
                                {item.value}
                              </a>
                            ) : (
                              item.value
                            )}
                          </dd>
                        </div>
                      </div>
                    );
                  })}
                  {!settings?.address?.trim() ? (
                    <div className="flex items-start gap-3">
                      <div className="rounded-lg bg-red-50 p-2 text-[#E52424]">
                        <MapPin className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <dt className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                          Arena Location
                        </dt>
                        <dd className="mt-0.5">
                          <a
                            href={mapsUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-semibold text-[#171717] underline decoration-zinc-300 underline-offset-4 transition hover:text-[#E52424] hover:decoration-[#E52424]"
                          >
                            Find Us on Google Maps
                          </a>
                        </dd>
                      </div>
                    </div>
                  ) : null}
                </dl>
              ) : (
                <div className="mt-5 space-y-3">
                  <a
                    href={mapsUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-3 rounded-lg border border-zinc-200 bg-zinc-50 p-3.5 text-sm font-semibold text-[#171717] transition hover:border-[#E52424] hover:text-[#E52424]"
                  >
                    <MapPin className="h-4 w-4 shrink-0 text-[#E52424]" />
                    <span>Find Our Arena on Google Maps</span>
                  </a>
                  <p className="text-xs text-[#4B5563]">
                    Additional front desk details can be configured in Website Settings. Submit your
                    enquiry alongside and our team will reach out promptly.
                  </p>
                </div>
              )}

              <div className="mt-6 flex flex-col gap-2.5 border-t border-zinc-100 pt-4">
                <a
                  href={mapsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#0A0B0E] px-4 text-sm font-bold text-white transition hover:bg-[#E52424]"
                >
                  <MapPin className="h-4 w-4 text-[#D4AF37]" />
                  Get Directions
                  <ExternalLink className="h-4 w-4" />
                </a>

                {whatsappUrl ? (
                  <a
                    href={whatsappUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-zinc-300 bg-white px-4 text-sm font-bold text-[#171717] hover:border-[#0A0B0E]"
                  >
                    <MessageCircle className="h-4 w-4 text-[#E52424]" />
                    WhatsApp Enquiry
                  </a>
                ) : null}
              </div>
            </div>
          </div>

          {/* Enquiry Form */}
          <div className="lg:col-span-7">
            <div className="rounded-xl border border-zinc-200 bg-white p-6 shadow-sm sm:p-7">
              <h2 className="text-xl font-extrabold text-[#171717]">Enquire Now</h2>
              <p className="mt-1 text-sm text-[#4B5563]">
                Leave your contact details and our front desk staff will follow up.
              </p>

              {submitted ? (
                <div className="mt-5 flex items-start gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                  <div>
                    <p className="font-bold">Enquiry received</p>
                    <p className="mt-0.5 text-xs">
                      Thank you for contacting us. Our front desk team will review your message and
                      reach back soon.
                    </p>
                  </div>
                </div>
              ) : null}

              {enquiryMutation.isError ? (
                <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                  {extractApiError(enquiryMutation.error, "Could not submit your enquiry.")}
                </div>
              ) : null}

              <form onSubmit={handleSubmit} className="mt-5 space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-zinc-700">
                      Full Name *
                    </label>
                    <input
                      type="text"
                      required
                      minLength={2}
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Your name"
                      className="w-full rounded-lg border border-zinc-300 px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-zinc-700">
                      Mobile Number *
                    </label>
                    <input
                      type="tel"
                      required
                      minLength={8}
                      value={mobileNumber}
                      onChange={(e) => setMobileNumber(e.target.value)}
                      placeholder="+91 ..."
                      className="w-full rounded-lg border border-zinc-300 px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                    />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-zinc-700">
                      Email (Optional)
                    </label>
                    <input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full rounded-lg border border-zinc-300 px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-zinc-700">
                      Sport Interest
                    </label>
                    <select
                      value={sportInterest}
                      onChange={(e) => setSportInterest(e.target.value)}
                      className="w-full min-w-0 max-w-full rounded-lg border border-zinc-300 bg-white px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                    >
                      <option value="">General / Both Sports</option>
                      <option value="Badminton">Badminton</option>
                      <option value="Pickleball">Pickleball</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    Subject *
                  </label>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="e.g. Membership pass or personal training enquiry"
                    className="w-full rounded-lg border border-zinc-300 px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    Message *
                  </label>
                  <textarea
                    required
                    minLength={5}
                    rows={4}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Tell us how we can help..."
                    className="w-full rounded-lg border border-zinc-300 px-3 py-2.5 text-sm focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-red-600/15"
                  />
                </div>

                <button
                  type="submit"
                  disabled={enquiryMutation.isPending}
                  className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#E52424] px-6 text-sm font-bold text-white hover:bg-red-700 disabled:opacity-50 sm:w-auto"
                >
                  <Send className="h-4 w-4" />
                  {enquiryMutation.isPending ? "Submitting..." : "Submit Enquiry"}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
