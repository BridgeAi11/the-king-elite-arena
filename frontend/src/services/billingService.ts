import { apiClient } from "./api";
import type {
  CustomerMembership,
  InvoiceRecord,
  MembershipPlan,
  MembershipPlanPayload,
  MembershipSummaryReport,
  PaymentMethod,
  PaymentRecord,
  PaymentSummaryReport,
  RevenueReport,
} from "../types/billing";

export const billingService = {
  // Membership Plans
  async listPlans(params?: { sport_id?: string; active_only?: boolean }): Promise<MembershipPlan[]> {
    const { data } = await apiClient.get<MembershipPlan[]>("/membership-plans", { params });
    return data;
  },

  async createPlan(payload: MembershipPlanPayload): Promise<MembershipPlan> {
    const { data } = await apiClient.post<MembershipPlan>("/membership-plans", payload);
    return data;
  },

  async updatePlan(
    planId: string,
    payload: Partial<Omit<MembershipPlanPayload, "sport_id">>
  ): Promise<MembershipPlan> {
    const { data } = await apiClient.patch<MembershipPlan>(`/membership-plans/${planId}`, payload);
    return data;
  },

  // Customer Memberships
  async listMemberships(params?: {
    customer_id?: string;
    sport_id?: string;
    status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<CustomerMembership[]> {
    const { data } = await apiClient.get<CustomerMembership[]>("/memberships", { params });
    return data;
  },

  async getMembership(membershipId: string): Promise<CustomerMembership> {
    const { data } = await apiClient.get<CustomerMembership>(`/memberships/${membershipId}`);
    return data;
  },

  async assignMembership(payload: {
    customer_id: string;
    plan_id: string;
    start_date?: string;
    collect_payment: boolean;
    payment_method: PaymentMethod;
    upi_transaction_ref?: string;
    upi_verified: boolean;
    confirm_upi_received?: boolean;
    aadhaar_number?: string;
    aadhaar_consent?: boolean;
    aadhaar_purpose?: string;
    notes?: string;
  }): Promise<CustomerMembership> {
    const { data } = await apiClient.post<CustomerMembership>("/memberships", payload);
    return data;
  },

  async cancelMembership(membershipId: string, reason: string): Promise<CustomerMembership> {
    const { data } = await apiClient.post<CustomerMembership>(`/memberships/${membershipId}/cancel`, {
      reason,
    });
    return data;
  },

  // Payments
  async listPayments(params?: {
    customer_id?: string;
    booking_id?: string;
    payment_method?: string;
    payment_status?: string;
    date_from?: string;
    date_to?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<PaymentRecord[]> {
    const { data } = await apiClient.get<PaymentRecord[]>("/payments", { params });
    return data;
  },

  async createPayment(payload: {
    customer_id: string;
    booking_id?: string;
    booking_participant_id?: string;
    playing_session_id?: string;
    customer_membership_id?: string;
    invoice_id?: string;
    amount: number;
    payment_method: PaymentMethod;
    upi_transaction_ref?: string;
    verify_now?: boolean;
    confirm_upi_received?: boolean;
    idempotency_key?: string;
    notes?: string;
  }): Promise<PaymentRecord> {
    const { data } = await apiClient.post<PaymentRecord>("/payments", payload);
    return data;
  },

  async verifyPayment(
    paymentId: string,
    payload: { upi_transaction_ref?: string; notes?: string }
  ): Promise<PaymentRecord> {
    const { data } = await apiClient.post<PaymentRecord>(`/payments/${paymentId}/verify`, payload);
    return data;
  },

  async refundPayment(
    paymentId: string,
    payload: { refund_amount?: number; reason: string }
  ): Promise<PaymentRecord> {
    const { data } = await apiClient.post<PaymentRecord>(`/payments/${paymentId}/refund`, payload);
    return data;
  },

  // Invoices
  async listInvoices(params?: {
    customer_id?: string;
    invoice_status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<InvoiceRecord[]> {
    const { data } = await apiClient.get<InvoiceRecord[]>("/invoices", { params });
    return data;
  },

  async createInvoice(payload: {
    customer_id: string;
    booking_id?: string;
    playing_session_id?: string;
    customer_membership_id?: string;
    sport_id?: string;
    discount_amount?: number;
    additional_items?: Array<{
      item_type: string;
      description: string;
      duration_minutes?: number;
      quantity: number;
      unit_price: number;
    }>;
    notes?: string;
  }): Promise<InvoiceRecord> {
    const { data } = await apiClient.post<InvoiceRecord>("/invoices", payload);
    return data;
  },

  async getPrintableInvoiceHtml(invoiceId: string): Promise<string> {
    const { data } = await apiClient.get<string>(`/invoices/${invoiceId}/print`, {
      responseType: "text",
    });
    return data;
  },

  // Reports
  async getRevenueReport(params?: {
    period?: "today" | "week" | "month" | "all";
    date_from?: string;
    date_to?: string;
    sport_id?: string;
    payment_method?: string;
    payment_status?: string;
  }): Promise<RevenueReport> {
    const { data } = await apiClient.get<RevenueReport>("/reports/revenue", { params });
    return data;
  },

  async getMembershipSummary(sportId?: string): Promise<MembershipSummaryReport> {
    const { data } = await apiClient.get<MembershipSummaryReport>("/reports/membership-summary", {
      params: sportId ? { sport_id: sportId } : undefined,
    });
    return data;
  },

  async getPaymentSummary(params?: {
    date_from?: string;
    date_to?: string;
    payment_method?: string;
    payment_status?: string;
  }): Promise<PaymentSummaryReport> {
    const { data } = await apiClient.get<PaymentSummaryReport>("/reports/payment-summary", {
      params,
    });
    return data;
  },
};
