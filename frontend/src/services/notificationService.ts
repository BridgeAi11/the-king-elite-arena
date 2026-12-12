import { apiClient } from "./api";
import type {
  NotificationChannel,
  NotificationLog,
  NotificationSettings,
  NotificationTemplate,
  ReminderRunResponse,
} from "../types/phase5";

export const notificationService = {
  async getSettings(): Promise<NotificationSettings> {
    const { data } = await apiClient.get<NotificationSettings>("/notifications/settings");
    return data;
  },

  async updateSettings(
    payload: Partial<
      Omit<
        NotificationSettings,
        "id" | "sms_api_key_configured" | "whatsapp_api_key_configured" | "sender_id" | "updated_at"
      >
    >
  ): Promise<NotificationSettings> {
    const { data } = await apiClient.put<NotificationSettings>("/notifications/settings", payload);
    return data;
  },

  async listTemplates(params?: {
    event_type?: string;
    channel?: NotificationChannel;
  }): Promise<NotificationTemplate[]> {
    const { data } = await apiClient.get<NotificationTemplate[]>("/notifications/templates", {
      params,
    });
    return data;
  },

  async updateTemplate(
    templateId: string,
    payload: Partial<{ name: string; body_template: string; is_active: boolean }>
  ): Promise<NotificationTemplate> {
    const { data } = await apiClient.patch<NotificationTemplate>(
      `/notifications/templates/${templateId}`,
      payload
    );
    return data;
  },

  async listLogs(params?: {
    customer_id?: string;
    channel?: string;
    event_type?: string;
    status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<NotificationLog[]> {
    const { data } = await apiClient.get<NotificationLog[]>("/notifications/logs", { params });
    return data;
  },

  async sendNotification(payload: {
    customer_id?: string;
    channel: NotificationChannel;
    event_type: string;
    recipient_phone?: string;
    variables?: Record<string, string>;
    custom_message?: string;
    idempotency_key?: string;
  }): Promise<NotificationLog> {
    const { data } = await apiClient.post<NotificationLog>("/notifications/send", payload);
    return data;
  },

  async retryNotification(
    notificationId: string,
    payload?: { override_phone?: string; override_message?: string }
  ): Promise<NotificationLog> {
    const { data } = await apiClient.post<NotificationLog>(
      `/notifications/${notificationId}/retry`,
      payload ?? {}
    );
    return data;
  },

  async runReminders(): Promise<ReminderRunResponse> {
    const { data } = await apiClient.post<ReminderRunResponse>("/notifications/run-reminders");
    return data;
  },
};
