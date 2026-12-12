import { apiClient } from "./api";
import type {
  FacilityInfo,
  FacilityInfoCreatePayload,
  PublicEnquiry,
  PublicEnquiryCreate,
  PublicMembershipPlan,
  PublicPricingRule,
  PublicSiteSettings,
  PublicSport,
  SiteSettingUpdatePayload,
} from "../types/website";

export const publicService = {
  async getSiteSettings(): Promise<PublicSiteSettings> {
    const res = await apiClient.get<PublicSiteSettings>("/public/site-settings");
    return res.data;
  },

  async getSports(): Promise<PublicSport[]> {
    const res = await apiClient.get<PublicSport[]>("/public/sports");
    return res.data;
  },

  async getFacilities(): Promise<FacilityInfo[]> {
    const res = await apiClient.get<FacilityInfo[]>("/public/facilities");
    return res.data;
  },

  async getMembershipPlans(sportId?: string): Promise<PublicMembershipPlan[]> {
    const res = await apiClient.get<PublicMembershipPlan[]>("/public/membership-plans", {
      params: sportId ? { sport_id: sportId } : undefined,
    });
    return res.data;
  },

  async getMembershipPlanDetail(planId: string): Promise<PublicMembershipPlan> {
    const res = await apiClient.get<PublicMembershipPlan>(`/public/membership-plans/${planId}`);
    return res.data;
  },

  async getPricing(sportId?: string): Promise<PublicPricingRule[]> {
    const res = await apiClient.get<PublicPricingRule[]>("/public/pricing", {
      params: sportId ? { sport_id: sportId } : undefined,
    });
    return res.data;
  },

  async submitEnquiry(payload: PublicEnquiryCreate): Promise<PublicEnquiry> {
    const res = await apiClient.post<PublicEnquiry>("/public/enquiries", payload);
    return res.data;
  },

  // Admin & Staff Website Management endpoints
  async getAdminSettings(): Promise<PublicSiteSettings> {
    const res = await apiClient.get<PublicSiteSettings>("/website/settings");
    return res.data;
  },

  async updateAdminSettings(payload: SiteSettingUpdatePayload): Promise<PublicSiteSettings> {
    const res = await apiClient.put<PublicSiteSettings>("/website/settings", payload);
    return res.data;
  },

  async listAdminFacilities(): Promise<FacilityInfo[]> {
    const res = await apiClient.get<FacilityInfo[]>("/website/facilities");
    return res.data;
  },

  async createAdminFacility(payload: FacilityInfoCreatePayload): Promise<FacilityInfo> {
    const res = await apiClient.post<FacilityInfo>("/website/facilities", payload);
    return res.data;
  },

  async updateAdminFacility(
    facilityId: string,
    payload: Partial<FacilityInfoCreatePayload>
  ): Promise<FacilityInfo> {
    const res = await apiClient.patch<FacilityInfo>(
      `/website/facilities/${facilityId}`,
      payload
    );
    return res.data;
  },

  async deleteAdminFacility(facilityId: string): Promise<void> {
    await apiClient.delete(`/website/facilities/${facilityId}`);
  },

  async listEnquiries(statusFilter?: "NEW" | "REVIEWED" | "CLOSED"): Promise<PublicEnquiry[]> {
    const res = await apiClient.get<PublicEnquiry[]>("/website/enquiries", {
      params: statusFilter ? { status: statusFilter } : undefined,
    });
    return res.data;
  },

  async updateEnquiry(
    enquiryId: string,
    payload: { status?: "NEW" | "REVIEWED" | "CLOSED"; staff_notes?: string | null }
  ): Promise<PublicEnquiry> {
    const res = await apiClient.patch<PublicEnquiry>(`/website/enquiries/${enquiryId}`, payload);
    return res.data;
  },
};
