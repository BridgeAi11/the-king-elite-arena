export interface MembershipPlan {
  id: string;
  name: string;
  sport_id: string;
  sport_name: string;
  price: string;
  validity_days: number;
  included_minutes: number;
  included_hours: string;
  grace_minutes: number;
  grace_hours: string;
  total_available_minutes: number;
  total_available_hours: string;
  additional_hour_rate: string;
  is_active: boolean;
  description: string | null;
  benefits?: string[];
  terms?: string | null;
  display_order?: number;
  show_on_website?: boolean;
  created_at: string;
  updated_at: string;
}

export interface MembershipPlanPayload {
  name: string;
  sport_id: string;
  price: number;
  validity_days: number;
  included_hours: number;
  grace_hours: number;
  additional_hour_rate: number;
  description?: string;
  benefits?: string[];
  terms?: string | null;
  display_order?: number;
  show_on_website?: boolean;
  is_active: boolean;
}

export interface MembershipTransaction {
  id: string;
  customer_membership_id: string;
  playing_session_id: string | null;
  transaction_type: string;
  minutes_delta: number;
  balance_before_minutes: number;
  balance_after_minutes: number;
  seconds_delta?: number;
  balance_before_seconds?: number;
  balance_after_seconds?: number;
  balance_category?: "ACTUAL" | "GRACE";
  actual_seconds_delta?: number;
  grace_seconds_delta?: number;
  grace_balance_before_seconds?: number;
  grace_balance_after_seconds?: number;
  duration_display?: string | null;
  notes: string | null;
  created_at: string;
}

export type MembershipStatus =
  | "ACTIVE"
  | "EXPIRED"
  | "EXHAUSTED"
  | "CANCELLED"
  | "PENDING_PAYMENT";

export interface CustomerMembership {
  id: string;
  customer_id: string;
  customer_name: string;
  customer_code: string;
  mobile_number: string;
  plan_id: string;
  plan_name: string;
  plan_price: string;
  sport_id: string;
  sport_name: string;
  total_minutes: number;
  reserved_minutes: number;
  consumed_minutes: number;
  remaining_minutes: number;
  total_seconds?: number;
  reserved_seconds?: number;
  consumed_seconds?: number;
  remaining_seconds?: number;
  grace_total_minutes?: number;
  grace_consumed_minutes?: number;
  grace_remaining_minutes?: number;
  grace_total_seconds?: number;
  grace_consumed_seconds?: number;
  grace_remaining_seconds?: number;
  grace_remaining_hours_display?: string;
  total_available_minutes?: number;
  total_available_seconds?: number;
  total_remaining_seconds?: number;
  total_remaining_hours_display?: string;
  consumed_minutes_decimal?: string;
  remaining_minutes_decimal?: string;
  remaining_hours_display: string;
  purchase_date: string;
  start_date: string;
  expiry_date: string;
  payment_status: string;
  status: MembershipStatus;
  has_aadhaar?: boolean;
  aadhaar_masked?: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  transactions: MembershipTransaction[];
}

export type PaymentMethod = "CASH" | "UPI_GPAY";
export type PaymentRecordStatus =
  | "PENDING"
  | "PARTIALLY_PAID"
  | "PAID"
  | "FAILED"
  | "REFUNDED"
  | "CANCELLED";

export interface PaymentRecord {
  id: string;
  receipt_number: string;
  idempotency_key: string | null;
  customer_id: string;
  customer_name: string;
  customer_code: string;
  mobile_number: string;
  booking_id: string | null;
  booking_reference: string | null;
  booking_participant_id: string | null;
  playing_session_id: string | null;
  session_code: string | null;
  customer_membership_id: string | null;
  invoice_id: string | null;
  invoice_number: string | null;
  amount: string;
  transaction_type?: string;
  payment_method: PaymentMethod;
  payment_status: PaymentRecordStatus;
  upi_transaction_ref: string | null;
  upi_verified: boolean;
  upi_verified_by: string | null;
  upi_verified_by_name: string | null;
  upi_verified_at: string | null;
  collected_by: string | null;
  collected_by_name: string | null;
  collected_at: string;
  refund_amount: string;
  refund_reason: string | null;
  refunded_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface InvoiceItem {
  id: string;
  item_type: string;
  description: string;
  duration_minutes: number | null;
  quantity: string;
  unit_price: string;
  line_total: string;
}

export interface InvoiceRecord {
  id: string;
  invoice_number: string;
  customer_id: string;
  customer_name: string;
  customer_mobile: string;
  booking_id: string | null;
  playing_session_id: string | null;
  customer_membership_id: string | null;
  sport_id: string | null;
  sport_name: string | null;
  subtotal_amount: string;
  discount_amount: string;
  total_amount: string;
  paid_amount: string;
  balance_due: string;
  invoice_status: string;
  issued_at: string;
  notes: string | null;
  items: InvoiceItem[];
}

export type RevenuePeriod = "all" | "today" | "week" | "month" | "custom";

export interface RevenueReport {
  total_revenue: string;
  cash_revenue: string;
  upi_revenue: string;
  membership_revenue: string;
  membership_cash_revenue: string;
  membership_upi_revenue: string;
  membership_transaction_count: number;
  booking_session_revenue: string;
  booking_cash_revenue: string;
  booking_upi_revenue: string;
  booking_payment_revenue: string;
  session_overtime_revenue: string;
  booking_transaction_count: number;
  refunded_total: string;
  pending_payments_amount: string;
  pending_payments_count: number;
  pending_upi_amount: string;
  pending_upi_count: number;
  outstanding_booking_amount: string;
  outstanding_booking_count: number;
  unpaid_additional_charges_amount: string;
  unpaid_additional_charges_count: number;
  period_start?: string | null;
  period_end?: string | null;
  by_sport: Array<{
    sport_name: string;
    total_amount: string;
    transaction_count: number;
  }>;
  daily_series: Array<{
    date: string;
    cash_amount: string;
    upi_amount: string;
    membership_amount: string;
    booking_amount: string;
    total_amount: string;
  }>;
}

export interface MembershipSummaryReport {
  total_memberships: number;
  active_count: number;
  expiring_soon_count: number;
  exhausted_count: number;
  expired_count: number;
  pending_payment_count: number;
  cancelled_count: number;
  total_membership_revenue: string;
}

export interface PaymentSummaryReport {
  todays_collection: string;
  today_cash: string;
  today_upi: string;
  total_paid_amount: string;
  total_pending_amount: string;
  total_refunded_amount: string;
  paid_count: number;
  pending_count: number;
  failed_count: number;
  refunded_count: number;
}
