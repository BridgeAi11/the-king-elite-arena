import { apiClient } from "./api";
import type {
  ActiveSessionsResponse,
  AttendanceEvent,
  CheckInPayload,
  CheckOutPayload,
  FacilityOccupancyDashboard,
  ManualCorrectionPayload,
  PlayingSession,
  SportOccupancy,
} from "../types/session";

export const sessionService = {
  async listSessions(params?: {
    status?: string;
    sport_id?: string;
    customer_id?: string;
    search?: string;
  }): Promise<PlayingSession[]> {
    const { data } = await apiClient.get<PlayingSession[]>("/sessions", { params });
    return data;
  },

  async getActiveSessions(): Promise<ActiveSessionsResponse> {
    const { data } = await apiClient.get<ActiveSessionsResponse>("/sessions/active");
    return data;
  },

  async getSession(sessionId: string): Promise<PlayingSession> {
    const { data } = await apiClient.get<PlayingSession>(`/sessions/${sessionId}`);
    return data;
  },

  async checkIn(payload: CheckInPayload): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>("/sessions/check-in", payload);
    return data;
  },

  async checkOut(payload: CheckOutPayload): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>("/sessions/check-out", payload);
    return data;
  },

  async pauseSession(sessionId: string, reason?: string): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>(`/sessions/${sessionId}/pause`, {
      verification_mode: "MANUAL_STAFF",
      reason: reason || undefined,
    });
    return data;
  },

  async resumeSession(sessionId: string, reason?: string): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>(`/sessions/${sessionId}/resume`, {
      verification_mode: "MANUAL_STAFF",
      reason: reason || undefined,
    });
    return data;
  },

  async completeSession(sessionId: string, reason?: string): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>(`/sessions/${sessionId}/complete`, {
      verification_mode: "MANUAL_STAFF",
      reason: reason || undefined,
    });
    return data;
  },

  async correctSession(
    sessionId: string,
    payload: ManualCorrectionPayload
  ): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>(`/sessions/${sessionId}/correct`, payload);
    return data;
  },

  async listAttendance(params?: {
    customer_id?: string;
    session_id?: string;
    event_type?: string;
  }): Promise<AttendanceEvent[]> {
    const { data } = await apiClient.get<AttendanceEvent[]>("/attendance", { params });
    return data;
  },

  async getFacilityOccupancy(): Promise<FacilityOccupancyDashboard> {
    const { data } = await apiClient.get<FacilityOccupancyDashboard>("/facility/occupancy");
    return data;
  },

  async listCapacities(): Promise<SportOccupancy[]> {
    const { data } = await apiClient.get<SportOccupancy[]>("/facility/capacity");
    return data;
  },

  async updateCapacity(
    sportId: string,
    payload: {
      max_players?: number;
      allow_admin_override?: boolean;
      reentry_window_minutes?: number;
      session_expiry_hours?: number;
    }
  ): Promise<SportOccupancy> {
    const { data } = await apiClient.patch<SportOccupancy>(`/facility/capacity/${sportId}`, payload);
    return data;
  },
};
