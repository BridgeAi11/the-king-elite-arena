import { apiClient } from "./api";
import type { CheckoutPaymentInput, PlayingSession } from "../types/session";
import type {
  BiometricDevice,
  BiometricDeviceHealth,
  BiometricEventRecord,
  BiometricIdentity,
  BiometricVerifyResult,
  DeviceStatus,
} from "../types/phase5";

export const biometricService = {
  async listDevices(activeOnly = false): Promise<BiometricDevice[]> {
    const { data } = await apiClient.get<BiometricDevice[]>("/biometrics/devices", {
      params: { active_only: activeOnly },
    });
    return data;
  },

  async registerDevice(payload: {
    device_code: string;
    name: string;
    provider_name: string;
    bridge_url?: string;
    location_label?: string;
    status: DeviceStatus;
  }): Promise<BiometricDevice> {
    const { data } = await apiClient.post<BiometricDevice>("/biometrics/devices", payload);
    return data;
  },

  async updateDevice(
    deviceId: string,
    payload: Partial<{
      name: string;
      provider_name: string;
      bridge_url: string;
      location_label: string;
      status: DeviceStatus;
      is_active: boolean;
      last_error_message: string;
    }>
  ): Promise<BiometricDevice> {
    const { data } = await apiClient.patch<BiometricDevice>(`/biometrics/devices/${deviceId}`, payload);
    return data;
  },

  async checkDeviceHealth(deviceId: string): Promise<BiometricDeviceHealth> {
    const { data } = await apiClient.get<BiometricDeviceHealth>(
      `/biometrics/devices/${deviceId}/health`
    );
    return data;
  },

  async listIdentities(params?: {
    customer_id?: string;
    status?: "ACTIVE" | "REVOKED";
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<BiometricIdentity[]> {
    const { data } = await apiClient.get<BiometricIdentity[]>("/biometrics/identities", { params });
    return data;
  },

  async enrollIdentity(payload: {
    customer_id: string;
    device_code: string;
    finger_label: "RIGHT_THUMB" | "RIGHT_INDEX" | "LEFT_THUMB" | "LEFT_INDEX" | "OTHER";
    consent_given: boolean;
    consent_type?: "BIOMETRIC" | "NON_BIOMETRIC_ALTERNATIVE";
    simulated_template_ref?: string;
  }): Promise<BiometricIdentity> {
    const { data } = await apiClient.post<BiometricIdentity>("/biometrics/enroll", payload);
    return data;
  },

  async deactivateIdentity(biometricId: string, reason: string): Promise<BiometricIdentity> {
    const { data } = await apiClient.post<BiometricIdentity>(
      `/biometrics/identities/${biometricId}/deactivate`,
      { reason }
    );
    return data;
  },

  async verifyScan(payload: {
    device_code: string;
    template_reference: string;
    external_event_id?: string;
  }): Promise<BiometricVerifyResult> {
    const { data } = await apiClient.post<BiometricVerifyResult>("/biometrics/verify", payload);
    return data;
  },

  async biometricCheckIn(payload: {
    device_code: string;
    template_reference?: string;
    customer_id?: string;
    booking_participant_id?: string;
    sport_id?: string;
    use_membership?: boolean;
    customer_membership_id?: string;
    manual_fallback?: boolean;
    fallback_reason?: string;
    capacity_override?: boolean;
    capacity_override_reason?: string;
    payment_override?: boolean;
    payment_override_reason?: string;
    external_event_id?: string;
    notes?: string;
  }): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>("/biometrics/check-in", payload);
    return data;
  },

  async biometricCheckOut(payload: {
    device_code: string;
    template_reference?: string;
    customer_id?: string;
    session_id?: string;
    action: "COMPLETE" | "PAUSE";
    manual_fallback?: boolean;
    fallback_reason?: string;
    external_event_id?: string;
    reason?: string;
    additional_payment?: CheckoutPaymentInput;
  }): Promise<PlayingSession> {
    const { data } = await apiClient.post<PlayingSession>("/biometrics/check-out", payload);
    return data;
  },

  async listEvents(params?: {
    device_code?: string;
    customer_id?: string;
    event_type?: string;
    verification_result?: string;
    date_from?: string;
    date_to?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<BiometricEventRecord[]> {
    const { data } = await apiClient.get<BiometricEventRecord[]>("/biometrics/events", { params });
    return data;
  },
};
