export type SessionStatus =
  | "NOT_STARTED"
  | "ACTIVE"
  | "PAUSED"
  | "COMPLETED"
  | "OVERTIME"
  | "CANCELLED";

export type VerificationMode = "MANUAL_STAFF" | "BIOMETRIC" | "ADMIN_OVERRIDE";

export interface PlayingSession {
  id: string;
  session_code: string;
  customer_id: string;
  customer_name: string;
  customer_code: string;
  mobile_number: string;
  booking_id: string | null;
  booking_reference: string | null;
  booking_participant_id: string | null;
  customer_membership_id?: string | null;
  is_membership_session?: boolean;
  session_mode?: "BOOKING" | "BOOKED_MEMBERSHIP" | "MEMBERSHIP_OPEN" | string;
  membership_plan_name?: string | null;
  membership_remaining_seconds?: number | null;
  membership_remaining_display?: string | null;
  membership_deducted_seconds?: number | null;
  membership_actual_deducted_seconds?: number | null;
  membership_grace_deducted_seconds?: number | null;
  sport_id: string;
  sport_name: string;
  check_in_at: string;
  check_in_at_ist: string;
  expected_end_at: string;
  expected_end_at_ist: string;
  check_out_at: string | null;
  check_out_at_ist: string | null;
  paused_at: string | null;
  last_resumed_at: string | null;
  total_paused_seconds: number;
  accumulated_active_seconds: number;
  allowed_minutes: number;
  consumed_minutes: number;
  overtime_minutes: number;
  elapsed_seconds: number;
  remaining_seconds: number;
  overtime_seconds: number;
  server_time_utc: string;
  additional_charge: string;
  additional_charge_paid: string;
  additional_charge_due: string;
  additional_payment_status: string;
  session_status: SessionStatus;
  capacity_override_used: boolean;
  capacity_override_reason: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ActiveSessionsResponse {
  server_time_utc: string;
  sessions: PlayingSession[];
}

export interface AttendanceEvent {
  id: string;
  playing_session_id: string | null;
  session_code: string | null;
  customer_id: string;
  customer_name: string;
  customer_code: string;
  event_type: string;
  verification_mode: string;
  device_id: string | null;
  recorded_by: string | null;
  recorded_by_name: string | null;
  reason: string | null;
  event_timestamp: string;
  event_timestamp_ist: string;
  metadata: Record<string, unknown>;
}

export interface SportOccupancy {
  sport_id: string;
  sport_name: string;
  sport_slug: string;
  max_players: number;
  current_occupancy: number;
  available_capacity: number;
  utilization_pct: number;
  allow_admin_override: boolean;
  reentry_window_minutes: number;
  session_expiry_hours: number;
  active_count: number;
  paused_count: number;
  overtime_count: number;
  nearing_completion_count: number;
}

export interface FacilityOccupancyDashboard {
  server_time_utc: string;
  total_active_players: number;
  total_paused_players: number;
  total_overtime_players: number;
  sports: SportOccupancy[];
  nearing_completion: PlayingSession[];
  overtime_sessions: PlayingSession[];
  recent_check_ins: PlayingSession[];
  recent_check_outs: PlayingSession[];
}

export interface CheckoutPaymentInput {
  amount: number;
  payment_method: "CASH" | "UPI_GPAY";
  confirm_cash_collected?: boolean;
  upi_transaction_ref?: string;
  verify_now?: boolean;
  confirm_upi_received?: boolean;
  idempotency_key?: string;
  notes?: string;
}

export interface CheckInPayload {
  customer_id?: string;
  booking_participant_id?: string;
  sport_id?: string;
  use_membership?: boolean;
  customer_membership_id?: string;
  biometric_token?: string;
  verification_mode: VerificationMode;
  manual_override?: boolean;
  manual_override_reason?: string;
  device_id?: string;
  capacity_override?: boolean;
  capacity_override_reason?: string;
  payment_override?: boolean;
  payment_override_reason?: string;
  notes?: string;
}

export interface CheckOutPayload {
  session_id?: string;
  customer_id?: string;
  biometric_token?: string;
  action: "COMPLETE" | "PAUSE";
  verification_mode: VerificationMode;
  manual_override?: boolean;
  device_id?: string;
  reason?: string;
  additional_payment?: CheckoutPaymentInput;
}

export type CorrectionType =
  | "CORRECT_CHECK_IN"
  | "CORRECT_CHECK_OUT"
  | "FORCE_PAUSE"
  | "FORCE_RESUME"
  | "CANCEL_MISTAKEN_CHECK_IN";

export interface ManualCorrectionPayload {
  correction_type: CorrectionType;
  corrected_timestamp?: string;
  reason: string;
}
