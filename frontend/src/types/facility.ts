export type CustomerStatus = "ACTIVE" | "INACTIVE" | "SUSPENDED";

export interface Customer {
  id: string;
  customer_code: string;
  full_name: string;
  mobile_number: string;
  email: string | null;
  registration_date: string;
  biometric_status: string;
  non_biometric_consent: boolean;
  status: CustomerStatus;
  notes: string | null;
  has_aadhaar?: boolean;
  aadhaar_masked?: string | null;
  aadhaar_consent_given?: boolean;
  aadhaar_consent_at?: string | null;
  aadhaar_purpose?: string | null;
  merged_into_customer_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface CustomerCreatePayload {
  full_name: string;
  mobile_number: string;
  email?: string;
  notes?: string;
  reuse_existing?: boolean;
  aadhaar_number?: string;
  aadhaar_consent?: boolean;
  aadhaar_purpose?: string;
}

export interface CustomerUpdatePayload {
  full_name?: string;
  mobile_number?: string;
  email?: string;
  status?: CustomerStatus;
  notes?: string;
  aadhaar_number?: string;
  aadhaar_consent?: boolean;
  aadhaar_purpose?: string;
  clear_aadhaar?: boolean;
}

export interface DuplicateMobileDetail {
  code: "DUPLICATE_MOBILE";
  message: string;
  existing_customer: Customer;
}

export interface CustomerBookingSummaryItem {
  booking_id: string;
  booking_reference: string;
  sport_name: string;
  booking_type: "INDIVIDUAL" | "GROUP";
  booking_date: string;
  booking_status: BookingStatus;
  payment_status: PaymentStatus;
  total_participants: number;
  participant_allocated_minutes: number;
  participant_status: string;
  total_amount: string;
  is_primary_customer: boolean;
  created_at: string;
}

export interface CustomerHistoryResponse {
  customer: Customer;
  individual_bookings: CustomerBookingSummaryItem[];
  group_bookings: CustomerBookingSummaryItem[];
  payments: Array<{
    id: string;
    receipt_number: string;
    amount: string;
    payment_method: string;
    payment_status: string;
    collected_at: string;
  }>;
  memberships: Array<{
    id: string;
    sport_id: string;
    sport_name?: string;
    plan_name?: string;
    total_minutes: number;
    remaining_minutes: number;
    total_seconds?: number;
    consumed_seconds?: number;
    remaining_seconds?: number;
    remaining_hours_display?: string;
    grace_total_seconds?: number;
    grace_consumed_seconds?: number;
    grace_remaining_seconds?: number;
    grace_remaining_hours_display?: string;
    total_remaining_seconds?: number;
    total_remaining_hours_display?: string;
    start_date: string;
    expiry_date: string;
    status: string;
  }>;
  total_allocated_minutes: number;
  total_paid_amount: string;
}

export interface PricingRule {
  id: string;
  sport_id: string;
  sport_name: string | null;
  rule_name: string;
  hourly_rate: string;
  billing_increment_minutes: number;
  minimum_charge: string;
  overtime_rate_per_hour: string;
  grace_period_minutes: number;
  overtime_billing_unit_minutes: number;
  fixed_penalty_amount: string;
  effective_from: string | null;
  effective_to: string | null;
  allow_membership_overtime_deduction: boolean;
  allow_staff_extension: boolean;
  allow_manual_waiver_roles: string[];
  show_on_website?: boolean;
  public_conditions?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Sport {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  image_url?: string | null;
  show_on_website?: boolean;
  highlights?: string[];
  hourly_rate: string;
  overtime_rate_per_hour: string;
  min_billable_minutes: number;
  billing_increment_minutes: number;
  membership_eligible: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  capacity: {
    id: string;
    max_players: number;
    allow_admin_override: boolean;
  } | null;
  active_pricing_rule: PricingRule | null;
}

export interface SportCreatePayload {
  name: string;
  description?: string;
  image_url?: string | null;
  show_on_website?: boolean;
  highlights?: string[];
  hourly_rate: number;
  overtime_rate_per_hour: number;
  min_billable_minutes: number;
  billing_increment_minutes: number;
  membership_eligible: boolean;
  is_active: boolean;
  max_players: number;
}

export type SportUpdatePayload = Partial<SportCreatePayload>;

export interface PricingRuleCreatePayload {
  sport_id: string;
  rule_name: string;
  hourly_rate: number;
  billing_increment_minutes: number;
  minimum_charge: number;
  overtime_rate_per_hour: number;
  grace_period_minutes: number;
  overtime_billing_unit_minutes: number;
  fixed_penalty_amount: number;
  effective_from?: string | null;
  effective_to?: string | null;
  allow_membership_overtime_deduction: boolean;
  allow_staff_extension: boolean;
  show_on_website?: boolean;
  public_conditions?: string | null;
  is_active: boolean;
}

export type PricingRuleUpdatePayload = Partial<Omit<PricingRuleCreatePayload, "sport_id">>;

export type BookingType = "INDIVIDUAL" | "GROUP";
export type BookingStatus =
  | "CONFIRMED"
  | "PARTIALLY_STARTED"
  | "IN_PROGRESS"
  | "COMPLETED"
  | "CANCELLED";
export type PaymentStatus =
  | "PENDING"
  | "PARTIALLY_PAID"
  | "PAID"
  | "REFUNDED"
  | "CANCELLED";

export interface BookingParticipant {
  id: string;
  customer_id: string;
  customer_code: string;
  customer_name: string;
  mobile_number: string;
  allocated_minutes: number;
  consumed_minutes: number;
  unit_price: string;
  paid_amount: string;
  balance_due: string;
  payment_status: PaymentStatus;
  participant_status: string;
  expected_arrival_at: string | null;
  notes: string | null;
  created_at: string;
}

export interface Booking {
  id: string;
  booking_reference: string;
  primary_customer_id: string;
  primary_customer: {
    id: string;
    customer_code: string;
    full_name: string;
    mobile_number: string;
    status: string;
  };
  sport_id: string;
  sport: {
    id: string;
    name: string;
    slug: string;
    hourly_rate: string;
  };
  booking_type: BookingType;
  booking_date: string;
  valid_until: string | null;
  total_participants: number;
  total_allocated_minutes: number;
  total_player_hours: string;
  total_amount: string;
  paid_amount: string;
  balance_due: string;
  pending_upi_amount: string;
  payment_status: PaymentStatus;
  booking_status: BookingStatus;
  admin_payment_exception: boolean;
  admin_payment_exception_reason: string | null;
  notes: string | null;
  created_by: string | null;
  created_by_name: string | null;
  created_at: string;
  updated_at: string;
  participants: BookingParticipant[];
}

export interface BookingPaymentCollectionPayload {
  customer_id?: string;
  amount: number;
  payment_method: "CASH" | "UPI_GPAY";
  confirm_cash_collected?: boolean;
  upi_transaction_ref?: string;
  verify_now?: boolean;
  confirm_upi_received?: boolean;
  idempotency_key?: string;
  notes?: string;
}

export interface BookingParticipantPaymentPayload {
  customer_id: string;
  amount: number;
  payment_method: "CASH" | "UPI_GPAY";
  confirm_cash_collected?: boolean;
  upi_transaction_ref?: string;
  verify_now?: boolean;
  confirm_upi_received?: boolean;
  idempotency_key?: string;
  notes?: string;
}

export interface BookingCreatePayload {
  primary_customer_id: string;
  sport_id: string;
  booking_type: BookingType;
  booking_date: string;
  valid_until?: string | null;
  notes?: string;
  participants: Array<{
    customer_id: string;
    allocated_minutes: number;
    notes?: string;
  }>;
  payment?: BookingPaymentCollectionPayload;
  participant_payments?: BookingParticipantPaymentPayload[];
  covered_by_membership?: boolean;
  admin_payment_exception?: boolean;
  admin_payment_exception_reason?: string;
}
