from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, Field


VerificationMode = Literal["BIOMETRIC", "MANUAL_STAFF", "ADMIN_OVERRIDE"]


class CheckoutPaymentInput(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_method: Literal["CASH", "UPI_GPAY"]
    confirm_cash_collected: bool = False
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    verify_now: bool = False
    confirm_upi_received: Optional[bool] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=500)


class CheckInRequest(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    booking_participant_id: Optional[uuid.UUID] = None
    sport_id: Optional[uuid.UUID] = None
    use_membership: bool = False
    customer_membership_id: Optional[uuid.UUID] = None
    biometric_token: Optional[str] = Field(default=None, max_length=255)
    verification_mode: VerificationMode = "BIOMETRIC"
    manual_override: bool = False
    manual_override_reason: Optional[str] = Field(default=None, max_length=500)
    device_id: Optional[str] = Field(default=None, max_length=100)
    capacity_override: bool = False
    capacity_override_reason: Optional[str] = Field(default=None, max_length=500)
    payment_override: bool = False
    payment_override_reason: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=1000)


class CheckOutRequest(BaseModel):
    session_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    biometric_token: Optional[str] = Field(default=None, max_length=255)
    action: Literal["COMPLETE", "PAUSE"] = "COMPLETE"
    verification_mode: VerificationMode = "BIOMETRIC"
    manual_override: bool = False
    device_id: Optional[str] = Field(default=None, max_length=100)
    reason: Optional[str] = Field(default=None, max_length=500)
    additional_payment: Optional[CheckoutPaymentInput] = None


class SessionActionRequest(BaseModel):
    verification_mode: VerificationMode = "MANUAL_STAFF"
    reason: Optional[str] = Field(default=None, max_length=500)


class ManualCorrectionRequest(BaseModel):
    correction_type: Literal[
        "CORRECT_CHECK_IN",
        "CORRECT_CHECK_OUT",
        "FORCE_PAUSE",
        "FORCE_RESUME",
        "CANCEL_MISTAKEN_CHECK_IN",
    ]
    corrected_timestamp: Optional[datetime] = None
    reason: str = Field(..., min_length=3, max_length=500)


class FacilityCapacityUpdate(BaseModel):
    max_players: Optional[int] = Field(default=None, gt=0, le=500)
    allow_admin_override: Optional[bool] = None
    reentry_window_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    session_expiry_hours: Optional[int] = Field(default=None, gt=0, le=72)


class CapacityOverrideRequest(BaseModel):
    sport_id: uuid.UUID
    customer_id: uuid.UUID
    booking_participant_id: Optional[uuid.UUID] = None
    reason: str = Field(..., min_length=3, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=1000)


class SessionRead(BaseModel):
    id: uuid.UUID
    session_code: str
    customer_id: uuid.UUID
    customer_name: str
    customer_code: str
    mobile_number: str
    booking_id: Optional[uuid.UUID] = None
    booking_reference: Optional[str] = None
    booking_participant_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    is_membership_session: bool = False
    session_mode: str = "BOOKING"
    membership_plan_name: Optional[str] = None
    membership_remaining_seconds: Optional[int] = None
    membership_remaining_display: Optional[str] = None
    membership_deducted_seconds: Optional[int] = None
    membership_actual_deducted_seconds: Optional[int] = None
    membership_grace_deducted_seconds: Optional[int] = None
    sport_id: uuid.UUID
    sport_name: str
    check_in_at: datetime
    check_in_at_ist: str
    expected_end_at: datetime
    expected_end_at_ist: str
    check_out_at: Optional[datetime] = None
    check_out_at_ist: Optional[str] = None
    paused_at: Optional[datetime] = None
    last_resumed_at: Optional[datetime] = None
    total_paused_seconds: int
    accumulated_active_seconds: int
    allowed_minutes: int
    consumed_minutes: int
    overtime_minutes: int
    elapsed_seconds: int
    remaining_seconds: int
    overtime_seconds: int
    server_time_utc: datetime
    additional_charge: Decimal
    additional_charge_paid: Decimal = Decimal("0.00")
    additional_charge_due: Decimal = Decimal("0.00")
    additional_payment_status: str = "NONE"
    session_status: str
    capacity_override_used: bool
    capacity_override_reason: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ActiveSessionsResponse(BaseModel):
    server_time_utc: datetime
    sessions: List[SessionRead]


class AttendanceEventRead(BaseModel):
    id: uuid.UUID
    playing_session_id: Optional[uuid.UUID] = None
    session_code: Optional[str] = None
    customer_id: uuid.UUID
    customer_name: str
    customer_code: str
    event_type: str
    verification_mode: str
    device_id: Optional[str] = None
    recorded_by: Optional[uuid.UUID] = None
    recorded_by_name: Optional[str] = None
    reason: Optional[str] = None
    event_timestamp: datetime
    event_timestamp_ist: str
    metadata: Dict[str, Any]


class SportOccupancyRead(BaseModel):
    sport_id: uuid.UUID
    sport_name: str
    sport_slug: str
    max_players: int
    current_occupancy: int
    available_capacity: int
    utilization_pct: float
    allow_admin_override: bool
    reentry_window_minutes: int
    session_expiry_hours: int
    active_count: int
    paused_count: int
    overtime_count: int
    nearing_completion_count: int


class FacilityOccupancyDashboardRead(BaseModel):
    server_time_utc: datetime
    total_active_players: int
    total_paused_players: int
    total_overtime_players: int
    sports: List[SportOccupancyRead]
    nearing_completion: List[SessionRead]
    overtime_sessions: List[SessionRead]
    recent_check_ins: List[SessionRead]
    recent_check_outs: List[SessionRead]
