import { apiClient } from "./api";
import type {
  PricingRule,
  PricingRuleCreatePayload,
  PricingRuleUpdatePayload,
  Sport,
  SportCreatePayload,
  SportUpdatePayload,
} from "../types/facility";

export const facilityService = {
  async listSports(activeOnly?: boolean): Promise<Sport[]> {
    const { data } = await apiClient.get<Sport[]>("/sports", {
      params: activeOnly !== undefined ? { active_only: activeOnly } : undefined,
    });
    return data;
  },

  async createSport(payload: SportCreatePayload): Promise<Sport> {
    const { data } = await apiClient.post<Sport>("/sports", payload);
    return data;
  },

  async updateSport(sportId: string, payload: SportUpdatePayload): Promise<Sport> {
    const { data } = await apiClient.patch<Sport>(`/sports/${sportId}`, payload);
    return data;
  },

  async listPricingRules(params?: { sport_id?: string; active_only?: boolean }): Promise<PricingRule[]> {
    const { data } = await apiClient.get<PricingRule[]>("/pricing", { params });
    return data;
  },

  async createPricingRule(payload: PricingRuleCreatePayload): Promise<PricingRule> {
    const { data } = await apiClient.post<PricingRule>("/pricing", payload);
    return data;
  },

  async updatePricingRule(ruleId: string, payload: PricingRuleUpdatePayload): Promise<PricingRule> {
    const { data } = await apiClient.patch<PricingRule>(`/pricing/${ruleId}`, payload);
    return data;
  },
};
