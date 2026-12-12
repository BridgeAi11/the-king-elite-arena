import { apiClient } from "./api";
import type { Booking, BookingCreatePayload } from "../types/facility";

export const bookingService = {
  async listBookings(params?: {
    search?: string;
    sport_id?: string;
    booking_type?: string;
    booking_status?: string;
    payment_status?: string;
    date_from?: string;
    date_to?: string;
  }): Promise<Booking[]> {
    const { data } = await apiClient.get<Booking[]>("/bookings", { params });
    return data;
  },

  async getBooking(bookingId: string): Promise<Booking> {
    const { data } = await apiClient.get<Booking>(`/bookings/${bookingId}`);
    return data;
  },

  async createBooking(payload: BookingCreatePayload): Promise<Booking> {
    const { data } = await apiClient.post<Booking>("/bookings", payload);
    return data;
  },

  async updateBooking(
    bookingId: string,
    payload: {
      booking_date?: string;
      valid_until?: string | null;
      notes?: string;
      participant_updates?: Array<{
        participant_id: string;
        allocated_minutes: number;
        notes?: string;
      }>;
    }
  ): Promise<Booking> {
    const { data } = await apiClient.patch<Booking>(`/bookings/${bookingId}`, payload);
    return data;
  },

  async addParticipant(
    bookingId: string,
    payload: { customer_id: string; allocated_minutes: number; notes?: string }
  ): Promise<Booking> {
    const { data } = await apiClient.post<Booking>(`/bookings/${bookingId}/participants`, payload);
    return data;
  },

  async removeParticipant(bookingId: string, participantId: string): Promise<Booking> {
    const { data } = await apiClient.delete<Booking>(
      `/bookings/${bookingId}/participants/${participantId}`
    );
    return data;
  },

  async cancelBooking(bookingId: string, reason?: string): Promise<Booking> {
    const { data } = await apiClient.post<Booking>(`/bookings/${bookingId}/cancel`, {
      reason: reason || undefined,
    });
    return data;
  },
};
