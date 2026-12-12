export type DeviceStatus = "ONLINE" | "OFFLINE" | "DISCONNECTED" | "MAINTENANCE" | "INACTIVE";

export interface BiometricDevice {
  id: string;
  device_code: string;
  name: string;
  provider_name: string;
  bridge_url: string | null;
  location_label: string | null;
  status: DeviceStatus;
  is_active: boolean;
  last_heartbeat_at: string | null;
  last_error_message: string | null;
  firmware_version: string | null;
  created_at: string;
  updated_at: string;
}

export interface BiometricDeviceHealth {
  device_id: string;
  device_code: string;
  name: string;
  provider_name: string;
  status: string;
  is_active: boolean;
  online: boolean;
  last_heartbeat_at: string | null;
  error_message: string | null;
}

export interface BiometricIdentity {
  id: string;
  customer_id: string;
  customer_code: string;
  customer_name: string;
  mobile_number: string;
  provider_name: string;
  device_id: string | null;
  template_reference: string;
  has_template_hash: boolean;
  finger_label: string | null;
  consent_given: boolean;
  consent_type: string;
  status: "ACTIVE" | "REVOKED";
  registered_by: string | null;
  registered_by_name: string | null;
  registered_at: string;
  revoked_at: string | null;
}

export interface BiometricVerifyResult {
  matched: boolean;
  verification_result: string;
  customer_id: string | null;
  customer_code: string | null;
  customer_name: string | null;
  biometric_id: string | null;
  device_code: string;
  device_offline: boolean;
  manual_fallback_recommended: boolean;
  confidence_score: number | null;
  message: string;
  event_id: string | null;
}

export interface BiometricEventRecord {
  id: string;
  external_event_id: string | null;
  device_id: string | null;
  device_code: string | null;
  biometric_id: string | null;
  customer_id: string | null;
  customer_name: string | null;
  customer_code: string | null;
  playing_session_id: string | null;
  event_type: string;
  verification_result: string;
  provider_name: string;
  template_reference: string | null;
  confidence_score: string | null;
  processed_action: string | null;
  error_message: string | null;
  event_timestamp: string;
  recorded_by: string | null;
  created_at: string;
}

export type NotificationChannel = "SMS" | "WHATSAPP";

export interface NotificationTemplate {
  id: string;
  event_type: string;
  channel: NotificationChannel;
  name: string;
  body_template: string;
  is_active: boolean;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface NotificationSettings {
  id: string;
  sms_enabled: boolean;
  whatsapp_enabled: boolean;
  sms_provider: string;
  whatsapp_provider: string;
  expiry_reminder_days: number;
  low_balance_threshold_minutes: number;
  auto_send_booking_confirm: boolean;
  auto_send_booking_cancel: boolean;
  auto_send_membership_confirm: boolean;
  auto_send_payment_confirm: boolean;
  auto_send_invoice: boolean;
  sms_api_key_configured: boolean;
  whatsapp_api_key_configured: boolean;
  sender_id: string;
  updated_at: string;
}

export interface NotificationLog {
  id: string;
  idempotency_key: string | null;
  customer_id: string | null;
  customer_name: string | null;
  booking_id: string | null;
  customer_membership_id: string | null;
  payment_id: string | null;
  invoice_id: string | null;
  channel: NotificationChannel;
  event_type: string;
  recipient_phone: string;
  message_body: string;
  provider_name: string;
  provider_message_id: string | null;
  status: "QUEUED" | "SENT" | "FAILED";
  error_message: string | null;
  retry_count: number;
  last_retry_at: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface ReminderRunResponse {
  expiry_reminders_sent: number;
  low_balance_alerts_sent: number;
  skipped_duplicates: number;
  logs: NotificationLog[];
}
