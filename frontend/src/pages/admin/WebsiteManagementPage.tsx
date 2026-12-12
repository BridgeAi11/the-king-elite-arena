import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  Globe,
  Inbox,
  MapPin,
  Plus,
  Save,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { LoadingSkeleton } from "../../components/ui/LoadingSkeleton";
import { Modal } from "../../components/ui/Modal";
import { PageHeader } from "../../components/ui/PageHeader";
import { billingService } from "../../services/billingService";
import { facilityService } from "../../services/facilityService";
import { publicService } from "../../services/publicService";
import type {
  FacilityInfo,
  FacilityInfoCreatePayload,
  HighlightItem,
  PublicEnquiry,
} from "../../types/website";
import { extractApiError, formatCurrency, formatDateTime } from "../../utils/format";
import { Select } from "../../components/ui/Select";

type CmsTab = "hero_about" | "contact" | "facilities" | "catalog" | "enquiries";

export function WebsiteManagementPage() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<CmsTab>("hero_about");
  const [bannerMessage, setBannerMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Queries
  const settingsQuery = useQuery({
    queryKey: ["website", "settings"],
    queryFn: publicService.getAdminSettings,
  });

  const facilitiesQuery = useQuery({
    queryKey: ["website", "facilities"],
    queryFn: publicService.listAdminFacilities,
  });

  const sportsQuery = useQuery({
    queryKey: ["sports"],
    queryFn: () => facilityService.listSports(),
  });

  const plansQuery = useQuery({
    queryKey: ["membership-plans"],
    queryFn: () => billingService.listPlans(),
  });

  const pricingQuery = useQuery({
    queryKey: ["pricing-rules"],
    queryFn: () => facilityService.listPricingRules(),
  });

  const [enquiryStatusFilter, setEnquiryStatusFilter] = useState<"" | "NEW" | "REVIEWED" | "CLOSED">(
   ""
  );
  const enquiriesQuery = useQuery({
    queryKey: ["website", "enquiries", enquiryStatusFilter],
    queryFn: () =>
      publicService.listEnquiries(enquiryStatusFilter ? enquiryStatusFilter : undefined),
  });

  // Hero & About Form State
  const [websiteTitle, setWebsiteTitle] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [heroHeading, setHeroHeading] = useState("");
  const [heroSubheading, setHeroSubheading] = useState("");
  const [heroImagesText, setHeroImagesText] = useState("");
  const [aboutTitle, setAboutTitle] = useState("");
  const [aboutDescription, setAboutDescription] = useState("");
  const [aboutImageUrl, setAboutImageUrl] = useState("");
  const [mission, setMission] = useState("");
  const [vision, setVision] = useState("");
  const [whyChooseUs, setWhyChooseUs] = useState<HighlightItem[]>([]);

  // Contact Form State
  const [businessName, setBusinessName] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [googleMapsUrl, setGoogleMapsUrl] = useState("");
  const [operatingHours, setOperatingHours] = useState("");
  const [instagramUrl, setInstagramUrl] = useState("");
  const [facebookUrl, setFacebookUrl] = useState("");

  useEffect(() => {
    const s = settingsQuery.data;
    if (!s) return;
    setWebsiteTitle(s.website_title || "");
    setLogoUrl(s.logo_url || "");
    setHeroHeading(s.hero_heading || "");
    setHeroSubheading(s.hero_subheading || "");
    setHeroImagesText((s.hero_image_urls ?? []).join("\n"));
    setAboutTitle(s.about_title || "");
    setAboutDescription(s.about_description || "");
    setAboutImageUrl(s.about_image_url || "");
    setMission(s.mission || "");
    setVision(s.vision || "");
    setWhyChooseUs(s.why_choose_us ?? []);
    setBusinessName(s.business_name || "");
    setAddress(s.address || "");
    setPhone(s.phone || "");
    setEmail(s.email || "");
    setGoogleMapsUrl(s.google_maps_url || "https://maps.app.goo.gl/ibQcUj8Rr1ZhzPeo6");
    setOperatingHours(s.operating_hours || "");
    setInstagramUrl(s.social_links?.instagram || "");
    setFacebookUrl(s.social_links?.facebook || "");
  }, [settingsQuery.data]);

  const invalidatePublicWebsite = () => {
    queryClient.invalidateQueries({ queryKey: ["public"] });
    queryClient.invalidateQueries({ queryKey: ["website"] });
  };

  const settingsMutation = useMutation({
    mutationFn: publicService.updateAdminSettings,
    onSuccess: () => {
      setErrorMessage(null);
      setBannerMessage("Website settings saved and synced live to the public site.");
      invalidatePublicWebsite();
    },
    onError: (err) => {
      setBannerMessage(null);
      setErrorMessage(extractApiError(err, "Failed to update website settings."));
    },
  });

  const handleSaveHeroAbout = (e: FormEvent) => {
    e.preventDefault();
    settingsMutation.mutate({
      website_title: websiteTitle.trim(),
      logo_url: logoUrl.trim(),
      hero_heading: heroHeading.trim(),
      hero_subheading: heroSubheading.trim(),
      hero_image_urls: heroImagesText
        .split("\n")
        .map((u) => u.trim())
        .filter(Boolean),
      about_title: aboutTitle.trim(),
      about_description: aboutDescription.trim(),
      about_image_url: aboutImageUrl.trim(),
      mission: mission.trim(),
      vision: vision.trim(),
      why_choose_us: whyChooseUs.filter((item) => item.title.trim()),
    });
  };

  const handleSaveContact = (e: FormEvent) => {
    e.preventDefault();
    const social_links: Record<string, string> = {};
    if (instagramUrl.trim()) social_links.instagram = instagramUrl.trim();
    if (facebookUrl.trim()) social_links.facebook = facebookUrl.trim();
    settingsMutation.mutate({
      business_name: businessName.trim(),
      address: address.trim(),
      phone: phone.trim(),
      email: email.trim(),
      google_maps_url: googleMapsUrl.trim(),
      operating_hours: operatingHours.trim(),
      social_links,
    });
  };

  // Facility Modal State
  const [facilityModalOpen, setFacilityModalOpen] = useState(false);
  const [editingFacility, setEditingFacility] = useState<FacilityInfo | null>(null);
  const [deletingFacility, setDeletingFacility] = useState<FacilityInfo | null>(null);
  const [facName, setFacName] = useState("");
  const [facSportType, setFacSportType] = useState("Badminton");
  const [facSportId, setFacSportId] = useState("");
  const [facCourtCount, setFacCourtCount] = useState("");
  const [facDescription, setFacDescription] = useState("");
  const [facAmenities, setFacAmenities] = useState("");
  const [facEquipment, setFacEquipment] = useState("");
  const [facHours, setFacHours] = useState("");
  const [facLocationNote, setFacLocationNote] = useState("");
  const [facRules, setFacRules] = useState("");
  const [facImages, setFacImages] = useState("");
  const [facOrder, setFacOrder] = useState("0");
  const [facVisible, setFacVisible] = useState(true);
  const [facActive, setFacActive] = useState(true);

  const openFacilityModal = (facility?: FacilityInfo) => {
    setErrorMessage(null);
    if (facility) {
      setEditingFacility(facility);
      setFacName(facility.name);
      setFacSportType(facility.sport_type);
      setFacSportId(facility.sport_id || "");
      setFacCourtCount(facility.court_count !== null ? String(facility.court_count) : "");
      setFacDescription(facility.description);
      setFacAmenities((facility.amenities ?? []).join(", "));
      setFacEquipment(facility.equipment_info || "");
      setFacHours(facility.operating_hours || "");
      setFacLocationNote(facility.location_note || "");
      setFacRules(facility.rules || "");
      setFacImages((facility.image_urls ?? []).join("\n"));
      setFacOrder(String(facility.display_order ?? 0));
      setFacVisible(facility.is_visible);
      setFacActive(facility.is_active);
    } else {
      setEditingFacility(null);
      setFacName("");
      setFacSportType("Badminton");
      setFacSportId("");
      setFacCourtCount("");
      setFacDescription("");
      setFacAmenities("");
      setFacEquipment("");
      setFacHours("");
      setFacLocationNote("");
      setFacRules("");
      setFacImages("");
      setFacOrder("0");
      setFacVisible(true);
      setFacActive(true);
    }
    setFacilityModalOpen(true);
  };

  const facilitySaveMutation = useMutation({
    mutationFn: (payload: FacilityInfoCreatePayload) =>
      editingFacility
        ? publicService.updateAdminFacility(editingFacility.id, payload)
        : publicService.createAdminFacility(payload),
    onSuccess: () => {
      setFacilityModalOpen(false);
      setBannerMessage("Facility entry updated on the public website.");
      invalidatePublicWebsite();
    },
    onError: (err) => {
      setErrorMessage(extractApiError(err, "Failed to save facility details."));
    },
  });

  const facilityDeleteMutation = useMutation({
    mutationFn: (id: string) => publicService.deleteAdminFacility(id),
    onSuccess: () => {
      setDeletingFacility(null);
      setBannerMessage("Facility entry deleted.");
      invalidatePublicWebsite();
    },
    onError: (err) => setErrorMessage(extractApiError(err, "Could not delete facility.")),
  });

  const handleSubmitFacility = (e: FormEvent) => {
    e.preventDefault();
    facilitySaveMutation.mutate({
      sport_id: facSportId || null,
      name: facName.trim(),
      sport_type: facSportType.trim(),
      court_count: facCourtCount.trim() ? Number(facCourtCount) : null,
      description: facDescription.trim(),
      amenities: facAmenities
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      equipment_info: facEquipment.trim() || null,
      operating_hours: facHours.trim() || null,
      location_note: facLocationNote.trim() || null,
      rules: facRules.trim() || null,
      image_urls: facImages
        .split("\n")
        .map((u) => u.trim())
        .filter(Boolean),
      display_order: Number(facOrder) || 0,
      is_visible: facVisible,
      is_active: facActive,
    });
  };

  // Visibility toggles for Sports / Plans / Pricing
  const toggleSportWebsiteMutation = useMutation({
    mutationFn: ({ id, show }: { id: string; show: boolean }) =>
      facilityService.updateSport(id, { show_on_website: show }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sports"] });
      invalidatePublicWebsite();
      setBannerMessage("Updated sport public display setting.");
    },
  });

  const togglePlanWebsiteMutation = useMutation({
    mutationFn: ({ id, show }: { id: string; show: boolean }) =>
      billingService.updatePlan(id, { show_on_website: show }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["membership-plans"] });
      invalidatePublicWebsite();
      setBannerMessage("Updated membership plan public display setting.");
    },
  });

  const togglePricingWebsiteMutation = useMutation({
    mutationFn: ({ id, show }: { id: string; show: boolean }) =>
      facilityService.updatePricingRule(id, { show_on_website: show }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["pricing-rules"] });
      invalidatePublicWebsite();
      setBannerMessage("Updated pricing schedule public visibility.");
    },
  });

  // Enquiry management
  const enquiryMutation = useMutation({
    mutationFn: ({
      id,
      status,
      staff_notes,
    }: {
      id: string;
      status: PublicEnquiry["status"];
      staff_notes?: string | null;
    }) => publicService.updateEnquiry(id, { status, staff_notes }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["website", "enquiries"] });
      setBannerMessage("Enquiry status updated.");
    },
  });

  const tabs: Array<{ id: CmsTab; label: string; icon: typeof Globe }> = [
    { id: "hero_about", label: "Hero & About", icon: Globe },
    { id: "contact", label: "Contact & Hours", icon: MapPin },
    { id: "facilities", label: "Facilities", icon: Building2 },
    { id: "catalog", label: "Public Visibility", icon: SlidersHorizontal },
    { id: "enquiries", label: "Visitor Enquiries", icon: Inbox },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Public Website CMS"
        title="Website & Content Management"
        description="Control public hero text, about narrative, facility showcase cards, contact information, visibility toggles, and visitor enquiries."
        actions={
          <a
            href="/"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 rounded-xl border border-zinc-300 bg-white px-4 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
          >
            <Globe className="h-4 w-4 text-[#E52424]" />
            Preview Public Site
          </a>
        }
      />

      {bannerMessage ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{bannerMessage}</span>
        </div>
      ) : null}

      {errorMessage ? (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {errorMessage}
        </div>
      ) : null}

      {/* Scroll-safe Responsive Tabs */}
      <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveTab(tab.id);
                setBannerMessage(null);
                setErrorMessage(null);
              }}
              className={`inline-flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition sm:text-sm ${
                isActive
                  ? "bg-[#E52424] text-white shadow-sm"
                  : "border border-[#E5E7EB] bg-white text-zinc-700 hover:bg-zinc-100"
              }`}
            >
              <Icon className={`h-4 w-4 ${isActive ? "text-red-400" : "text-zinc-500"}`} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab 1: Hero & About */}
      {activeTab === "hero_about" ? (
        settingsQuery.isLoading ? (
          <LoadingSkeleton rows={4} />
        ) : (
          <Card>
            <form onSubmit={handleSaveHeroAbout} className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    Website Title
                  </label>
                  <input
                    type="text"
                    required
                    value={websiteTitle}
                    onChange={(e) => setWebsiteTitle(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    Official Logo URL
                  </label>
                  <input
                    type="text"
                    required
                    value={logoUrl}
                    onChange={(e) => setLogoUrl(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Hero Main Heading
                </label>
                <input
                  type="text"
                  required
                  value={heroHeading}
                  onChange={(e) => setHeroHeading(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Hero Subheading
                </label>
                <textarea
                  rows={2}
                  value={heroSubheading}
                  onChange={(e) => setHeroSubheading(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    Hero Image URLs (one per line, optional)
                  </label>
                  <textarea
                    rows={2}
                    value={heroImagesText}
                    onChange={(e) => setHeroImagesText(e.target.value)}
                    placeholder="https://..."
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">
                    About Section Image URL (optional)
                  </label>
                  <input
                    type="text"
                    value={aboutImageUrl}
                    onChange={(e) => setAboutImageUrl(e.target.value)}
                    placeholder="https://..."
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
              </div>

              <div className="border-t border-[#E5E7EB] pt-4">
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  About Page Title
                </label>
                <input
                  type="text"
                  value={aboutTitle}
                  onChange={(e) => setAboutTitle(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  About Description
                </label>
                <textarea
                  rows={3}
                  value={aboutDescription}
                  onChange={(e) => setAboutDescription(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">Mission</label>
                  <textarea
                    rows={3}
                    value={mission}
                    onChange={(e) => setMission(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-zinc-700">Vision</label>
                  <textarea
                    rows={3}
                    value={vision}
                    onChange={(e) => setVision(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                  />
                </div>
              </div>

              {/* Why Choose Us Highlights */}
              <div className="border-t border-[#E5E7EB] pt-4">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-[#171717]">
                    Why Choose Us Highlights (Public Home Page)
                  </h3>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      setWhyChooseUs((prev) => [...prev, { title: "", description: "" }])
                    }
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add Card
                  </Button>
                </div>
                <div className="space-y-3">
                  {whyChooseUs.map((item, idx) => (
                    <div
                      key={idx}
                      className="grid gap-2 rounded-xl border border-[#E5E7EB] bg-zinc-50 p-3 sm:grid-cols-12"
                    >
                      <input
                        type="text"
                        placeholder="Highlight title"
                        value={item.title}
                        onChange={(e) =>
                          setWhyChooseUs((prev) =>
                            prev.map((row, i) =>
                              i === idx ? { ...row, title: e.target.value } : row
                            )
                          )
                        }
                        className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm sm:col-span-4"
                      />
                      <input
                        type="text"
                        placeholder="Description"
                        value={item.description}
                        onChange={(e) =>
                          setWhyChooseUs((prev) =>
                            prev.map((row, i) =>
                              i === idx ? { ...row, description: e.target.value } : row
                            )
                          )
                        }
                        className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm sm:col-span-7"
                      />
                      <button
                        type="button"
                        onClick={() =>
                          setWhyChooseUs((prev) => prev.filter((_, i) => i !== idx))
                        }
                        aria-label="Remove highlight"
                        className="inline-flex items-center justify-center rounded-xl border border-red-200 bg-white p-2 text-[#E52424] hover:bg-red-50 sm:col-span-1"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex justify-end">
                <Button type="submit" disabled={settingsMutation.isPending}>
                  <Save className="h-4 w-4" />
                  {settingsMutation.isPending ? "Saving..." : "Save Hero & About"}
                </Button>
              </div>
            </form>
          </Card>
        )
      ) : null}

      {/* Tab 2: Contact & Hours */}
      {activeTab === "contact" ? (
        <Card>
          <form onSubmit={handleSaveContact} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Business Name
                </label>
                <input
                  type="text"
                  value={businessName}
                  onChange={(e) => setBusinessName(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Operating Hours
                </label>
                <input
                  type="text"
                  value={operatingHours}
                  onChange={(e) => setOperatingHours(e.target.value)}
                  placeholder="e.g. 05:30 AM - 11:00 PM Daily"
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Contact Phone
                </label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 ..."
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Contact Email
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="frontdesk@..."
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Arena Address
              </label>
              <textarea
                rows={2}
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Google Maps Link (optional)
              </label>
              <input
                type="url"
                value={googleMapsUrl}
                onChange={(e) => setGoogleMapsUrl(e.target.value)}
                placeholder="https://maps.app.goo.gl/ibQcUj8Rr1ZhzPeo6"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Instagram URL
                </label>
                <input
                  type="url"
                  value={instagramUrl}
                  onChange={(e) => setInstagramUrl(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-zinc-700">
                  Facebook URL
                </label>
                <input
                  type="url"
                  value={facebookUrl}
                  onChange={(e) => setFacebookUrl(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3.5 py-2 text-sm focus:border-red-600 focus:outline-none"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={settingsMutation.isPending}>
                <Save className="h-4 w-4" />
                {settingsMutation.isPending ? "Saving..." : "Save Contact Information"}
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      {/* Tab 3: Facilities Showcase */}
      {activeTab === "facilities" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-[#525252]">
              Manage descriptive arena facility cards published on <code>/facilities</code>.
            </p>
            <Button onClick={() => openFacilityModal()}>
              <Plus className="h-4 w-4" />
              Add Facility Card
            </Button>
          </div>

          {facilitiesQuery.isLoading ? (
            <LoadingSkeleton variant="cards" rows={2} />
          ) : (facilitiesQuery.data ?? []).length === 0 ? (
            <EmptyState
              icon={Building2}
              title="No facility cards yet"
              description="Add shared Badminton or Pickleball facility zones to display on the public website."
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {(facilitiesQuery.data ?? []).map((fac) => (
                <Card key={fac.id} className="flex flex-col justify-between">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-xs font-bold uppercase tracking-wider text-[#E52424]">
                          {fac.sport_type}
                        </span>
                        <h3 className="text-base font-bold text-[#171717]">{fac.name}</h3>
                      </div>
                      <StatusBadge
                        label={fac.is_visible && fac.is_active ? "Visible" : "Hidden"}
                        tone={fac.is_visible && fac.is_active ? "success" : "slate"}
                      />
                    </div>
                    <p className="mt-2 text-sm text-[#525252]">{fac.description}</p>
                    <p className="mt-2 text-xs text-zinc-500">
                      Courts: {fac.court_count ?? "Shared Floor"} &bull; Order: {fac.display_order}
                    </p>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2 border-t border-zinc-100 pt-3">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => openFacilityModal(fac)}
                    >
                      Edit
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        publicService
                          .updateAdminFacility(fac.id, { is_visible: !fac.is_visible })
                          .then(invalidatePublicWebsite)
                      }
                    >
                      {fac.is_visible ? (
                        <>
                          <EyeOff className="h-3.5 w-3.5" /> Hide
                        </>
                      ) : (
                        <>
                          <Eye className="h-3.5 w-3.5" /> Show
                        </>
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeletingFacility(fac)}
                      className="text-[#E52424] hover:bg-red-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      ) : null}

      {/* Tab 4: Sports, Pricing & Membership Visibility */}
      {activeTab === "catalog" ? (
        <div className="space-y-6">
          <Card>
            <h3 className="text-base font-bold text-[#171717]">Sports Public Visibility</h3>
            <p className="mt-0.5 text-xs text-zinc-500">
              Control which active sports are listed on <code>/sports</code> and home page.
            </p>
            <div className="mt-4 divide-y divide-zinc-100">
              {(sportsQuery.data ?? []).map((s) => (
                <div
                  key={s.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div>
                    <p className="text-sm font-bold text-[#171717]">{s.name}</p>
                    <p className="text-xs text-zinc-500">
                      Hourly Rate: {formatCurrency(s.hourly_rate)}
                    </p>
                  </div>
                  <Button
                    variant={s.show_on_website !== false ? "dark" : "secondary"}
                    size="sm"
                    onClick={() =>
                      toggleSportWebsiteMutation.mutate({
                        id: s.id,
                        show: !(s.show_on_website !== false),
                      })
                    }
                  >
                    {s.show_on_website !== false ? "Shown on Website" : "Hidden"}
                  </Button>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h3 className="text-base font-bold text-[#171717]">
              Membership Plans Public Visibility
            </h3>
            <p className="mt-0.5 text-xs text-zinc-500">
              Inactive plans are always excluded. Toggle public listing per plan below.
            </p>
            <div className="mt-4 divide-y divide-zinc-100">
              {(plansQuery.data ?? []).map((plan) => (
                <div
                  key={plan.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div>
                    <p className="text-sm font-bold text-[#171717]">{plan.name}</p>
                    <p className="text-xs text-zinc-500">
                      {plan.sport_name} &bull; {formatCurrency(plan.price)} &bull;{" "}
                      {plan.validity_days}d
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      label={plan.is_active ? "Active" : "Inactive"}
                      tone={plan.is_active ? "success" : "slate"}
                    />
                    <Button
                      variant={plan.show_on_website !== false ? "dark" : "secondary"}
                      size="sm"
                      onClick={() =>
                        togglePlanWebsiteMutation.mutate({
                          id: plan.id,
                          show: !(plan.show_on_website !== false),
                        })
                      }
                    >
                      {plan.show_on_website !== false ? "Published" : "Hidden"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h3 className="text-base font-bold text-[#171717]">
              Pricing Rules Public Visibility
            </h3>
            <div className="mt-4 divide-y divide-zinc-100">
              {(pricingQuery.data ?? []).map((rule) => (
                <div
                  key={rule.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div>
                    <p className="text-sm font-bold text-[#171717]">{rule.rule_name}</p>
                    <p className="text-xs text-zinc-500">
                      {rule.sport_name} &bull; {formatCurrency(rule.hourly_rate)}/hr
                    </p>
                  </div>
                  <Button
                    variant={rule.show_on_website !== false ? "dark" : "secondary"}
                    size="sm"
                    onClick={() =>
                      togglePricingWebsiteMutation.mutate({
                        id: rule.id,
                        show: !(rule.show_on_website !== false),
                      })
                    }
                  >
                    {rule.show_on_website !== false ? "Published" : "Hidden"}
                  </Button>
                </div>
              ))}
            </div>
          </Card>
        </div>
      ) : null}

      {/* Tab 5: Visitor Enquiries */}
      {activeTab === "enquiries" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-[#525252]">
              Enquiries submitted through the public <code>/contact</code> form.
            </p>
            <div className="flex flex-wrap gap-2">
              {(["", "NEW", "REVIEWED", "CLOSED"] as const).map((status) => (
                <button
                  key={status || "ALL"}
                  type="button"
                  onClick={() => setEnquiryStatusFilter(status)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                    enquiryStatusFilter === status
                      ? "bg-[#E52424] text-white"
                      : "border border-[#E5E7EB] bg-white text-zinc-700 hover:bg-zinc-50"
                  }`}
                >
                  {status || "All"}
                </button>
              ))}
            </div>
          </div>

          {enquiriesQuery.isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : (enquiriesQuery.data ?? []).length === 0 ? (
            <EmptyState
              icon={Inbox}
              title="No visitor enquiries found"
              description="Messages submitted from the public Contact page will appear here."
            />
          ) : (
            <div className="space-y-3">
              {(enquiriesQuery.data ?? []).map((enq) => (
                <Card key={enq.id}>
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-bold text-[#171717]">{enq.subject}</h3>
                        <StatusBadge
                          label={enq.status}
                          tone={
                            enq.status === "NEW"
                              ? "crimson"
                              : enq.status === "REVIEWED"
                              ? "amber"
                              : "success"
                          }
                        />
                      </div>
                      <p className="text-xs font-medium text-[#525252]">
                        {enq.full_name} &bull; {enq.mobile_number}
                        {enq.email ? ` • ${enq.email}` : ""}
                        {enq.sport_interest ? ` • ${enq.sport_interest}` : ""} &bull;{" "}
                        {formatDateTime(enq.created_at)}
                      </p>
                      <p className="pt-1 text-sm text-zinc-700">{enq.message}</p>
                    </div>

                    <div className="flex flex-wrap gap-2 shrink-0">
                      {(["NEW", "REVIEWED", "CLOSED"] as const).map((nextStatus) => (
                        <button
                          key={nextStatus}
                          type="button"
                          disabled={enq.status === nextStatus || enquiryMutation.isPending}
                          onClick={() =>
                            enquiryMutation.mutate({ id: enq.id, status: nextStatus })
                          }
                          className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                            enq.status === nextStatus
                              ? "bg-[#E52424] text-white"
                              : "border border-[#E5E7EB] bg-white text-zinc-700 hover:bg-zinc-50"
                          }`}
                        >
                          {nextStatus}
                        </button>
                      ))}
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      ) : null}

      {/* Create/Edit Facility Modal */}
      <Modal
        open={facilityModalOpen}
        onClose={() => setFacilityModalOpen(false)}
        title={editingFacility ? "Edit Facility Showcase" : "Add Facility Showcase"}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmitFacility} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">Name *</label>
              <input
                type="text"
                required
                value={facName}
                onChange={(e) => setFacName(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Sport Label *
              </label>
              <input
                type="text"
                required
                value={facSportType}
                onChange={(e) => setFacSportType(e.target.value)}
                placeholder="Badminton / Pickleball"
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Linked Sport (optional)
              </label>
              <Select
                value={facSportId}
                onChange={(e) => setFacSportId(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">None</option>
                {(sportsQuery.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Court Count (optional)
              </label>
              <input
                type="number"
                min={1}
                value={facCourtCount}
                onChange={(e) => setFacCourtCount(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Display Order
              </label>
              <input
                type="number"
                value={facOrder}
                onChange={(e) => setFacOrder(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">Description *</label>
            <textarea
              required
              rows={3}
              value={facDescription}
              onChange={(e) => setFacDescription(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">
              Amenities (comma separated)
            </label>
            <input
              type="text"
              value={facAmenities}
              onChange={(e) => setFacAmenities(e.target.value)}
              placeholder="Cushioned Synthetic Courts, Pro LED Lighting"
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Equipment Note
              </label>
              <input
                type="text"
                value={facEquipment}
                onChange={(e) => setFacEquipment(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                Operating Hours
              </label>
              <input
                type="text"
                value={facHours}
                onChange={(e) => setFacHours(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">
              Image URLs (one per line, optional)
            </label>
            <textarea
              rows={2}
              value={facImages}
              onChange={(e) => setFacImages(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-wrap gap-6 pt-1 text-sm">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={facVisible}
                onChange={(e) => setFacVisible(e.target.checked)}
              />
              Visible on public website
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={facActive}
                onChange={(e) => setFacActive(e.target.checked)}
              />
              Active
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-3">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setFacilityModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={facilitySaveMutation.isPending}>
              {facilitySaveMutation.isPending ? "Saving..." : "Save Facility"}
            </Button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deletingFacility)}
        title="Delete facility card?"
        description={`Remove "${deletingFacility?.name}" from the website showcase? This cannot be undone.`}
        variant="danger"
        confirmLabel="Delete"
        isPending={facilityDeleteMutation.isPending}
        onCancel={() => setDeletingFacility(null)}
        onConfirm={() => deletingFacility && facilityDeleteMutation.mutate(deletingFacility.id)}
      />
    </div>
  );
}
