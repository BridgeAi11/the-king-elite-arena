import { apiClient } from "./api";
import type {
  Customer,
  CustomerCreatePayload,
  CustomerHistoryResponse,
  CustomerUpdatePayload,
} from "../types/facility";

export const customerService = {
  async listCustomers(params?: { search?: string; status?: string }): Promise<Customer[]> {
    const { data } = await apiClient.get<Customer[]>("/customers", { params });
    return data;
  },

  async createCustomer(payload: CustomerCreatePayload): Promise<Customer> {
    const { data } = await apiClient.post<Customer>("/customers", payload);
    return data;
  },

  async updateCustomer(customerId: string, payload: CustomerUpdatePayload): Promise<Customer> {
    const { data } = await apiClient.patch<Customer>(`/customers/${customerId}`, payload);
    return data;
  },

  async mergeCustomers(payload: {
    source_customer_id: string;
    target_customer_id: string;
    reason: string;
  }): Promise<Customer> {
    const { data } = await apiClient.post<Customer>("/customers/merge", payload);
    return data;
  },

  async getCustomerHistory(customerId: string): Promise<CustomerHistoryResponse> {
    const { data } = await apiClient.get<CustomerHistoryResponse>(`/customers/${customerId}/bookings`);
    return data;
  },

  async deleteCustomerAadhaar(customerId: string, reason?: string): Promise<Customer> {
    const { data } = await apiClient.delete<Customer>(`/customers/${customerId}/aadhaar`, {
      params: reason ? { reason } : undefined,
    });
    return data;
  },
};
