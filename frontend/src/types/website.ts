export interface HighlightItem {
  title: string;
  description: string;
}

export interface PublicSiteSettings {
  website_title: string;
  logo_url: string;
  hero_heading: string;
  hero_subheading: string;
  hero_image_urls: string[];
  about_title: string;
  about_description: string;
  mission: string;
  vision: string;
  about_image_url: string;
  facility_highlights: HighlightItem[];
  why_choose_us: HighlightItem[];
  business_name: string;
  address: string;
  phone: string;
  email: string;
  google_maps_url: string;
  operating_hours: string;
  social_links: Record<string, string>;
  updated_at?: string | null;
}

export interface PublicSport {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  image_url: string | null;
  highlights: string[];
  hourly_rate: string;
  overtime_rate_per_hour: string;
  min_billable_minutes: number;
  billing_increment_minutes: number;
  membership_eligible: boolean;
  is_active: boolean;
  max_players: number;
}

export interface FacilityInfo {
  id: string;
  sport_id: string | null;
  name: string;
  sport_type: string;
  court_count: number | null;
  description: string;
  amenities: string[];
  equipment_info: string | null;
  operating_hours: string | null;
  location_note: string | null;
  rules: string | null;
  image_urls: string[];
  display_order: number;
  is_visible: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PublicMembershipPlan {
  id: string;
  name: string;
  sport_id: string;
  sport_name: string | null;
  sport_slug: string | null;
  price: string;
  validity_days: number;
  included_minutes: number;
  included_hours: number;
  grace_minutes: number;
  grace_hours: number;
  total_available_minutes: number;
  total_available_hours: number;
  additional_hour_rate: string;
  description: string | null;
  benefits: string[];
  terms: string | null;
  display_order: number;
  is_active: boolean;
}

export interface PublicPricingRule {
  id: string;
  sport_id: string;
  sport_name: string | null;
  sport_slug: string | null;
  rule_name: string;
  hourly_rate: string;
  billing_increment_minutes: number;
  minimum_charge: string;
  overtime_rate_per_hour: string;
  grace_period_minutes: number;
  overtime_billing_unit_minutes: number;
  fixed_penalty_amount: string;
  effective_from: string;
  effective_to: string | null;
  public_conditions: string | null;
}

export interface PublicEnquiryCreate {
  full_name: string;
  mobile_number: string;
  email?: string;
  sport_interest?: string;
  subject: string;
  message: string;
}

export interface PublicEnquiry {
  id: string;
  full_name: string;
  mobile_number: string;
  email: string | null;
  sport_interest: string | null;
  subject: string;
  message: string;
  status: "NEW" | "REVIEWED" | "CLOSED";
  staff_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface SiteSettingUpdatePayload {
  website_title?: string;
  logo_url?: string;
  hero_heading?: string;
  hero_subheading?: string;
  hero_image_urls?: string[];
  about_title?: string;
  about_description?: string;
  mission?: string;
  vision?: string;
  about_image_url?: string;
  facility_highlights?: HighlightItem[];
  why_choose_us?: HighlightItem[];
  business_name?: string;
  address?: string;
  phone?: string;
  email?: string;
  google_maps_url?: string;
  operating_hours?: string;
  social_links?: Record<string, string>;
}

export interface FacilityInfoCreatePayload {
  sport_id?: string | null;
  name: string;
  sport_type: string;
  court_count?: number | null;
  description: string;
  amenities: string[];
  equipment_info?: string | null;
  operating_hours?: string | null;
  location_note?: string | null;
  rules?: string | null;
  image_urls: string[];
  display_order: number;
  is_visible: boolean;
  is_active: boolean;
}
