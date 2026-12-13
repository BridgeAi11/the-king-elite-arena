from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    mobile_number: str = Field(..., min_length=7, max_length=20)
    email: Optional[EmailStr] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    reuse_existing: bool = False
    aadhaar_number: Optional[str] = Field(default=None, max_length=20)
    aadhaar_consent: bool = False
    aadhaar_purpose: Optional[str] = Field(default=None, max_length=255)


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    mobile_number: Optional[str] = Field(default=None, min_length=7, max_length=20)
    email: Optional[EmailStr] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|SUSPENDED)$")
    notes: Optional[str] = Field(default=None, max_length=2000)
    aadhaar_number: Optional[str] = Field(default=None, max_length=20)
    aadhaar_consent: bool = False
    aadhaar_purpose: Optional[str] = Field(default=None, max_length=255)
    clear_aadhaar: bool = False


class CustomerMergeRequest(BaseModel):
    source_customer_id: uuid.UUID
    target_customer_id: uuid.UUID
    reason: str = Field(..., min_length=3, max_length=500)


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_code: str
    full_name: str
    mobile_number: str
    email: Optional[str] = None
    registration_date: datetime
    biometric_status: str
    non_biometric_consent: bool
    status: str
    notes: Optional[str] = None
    has_aadhaar: bool = False
    aadhaar_masked: Optional[str] = None
    aadhaar_consent_given: bool = False
    aadhaar_consent_at: Optional[datetime] = None
    aadhaar_purpose: Optional[str] = None
    merged_into_customer_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime


class CustomerAadhaarAccessRead(BaseModel):
    customer_id: uuid.UUID
    customer_code: str
    full_name: str
    has_aadhaar: bool
    aadhaar_masked: Optional[str] = None
    aadhaar_consent_given: bool
    aadhaar_consent_at: Optional[datetime] = None
    aadhaar_purpose: Optional[str] = None
    aadhaar_number: Optional[str] = None


class CustomerBookingSummaryItem(BaseModel):
    booking_id: uuid.UUID
    booking_reference: str
    sport_name: str
    booking_type: str
    booking_date: date
    booking_status: str
    payment_status: str
    total_participants: int
    participant_allocated_minutes: int
    participant_status: str
    total_amount: Decimal
    is_primary_customer: bool
    created_at: datetime


class CustomerPaymentSummaryItem(BaseModel):
    id: uuid.UUID
    receipt_number: str
    amount: Decimal
    payment_method: str
    payment_status: str
    collected_at: datetime


class CustomerMembershipSummaryItem(BaseModel):
    id: uuid.UUID
    sport_id: uuid.UUID
    sport_name: str = ""
    plan_name: str = ""
    total_minutes: int
    remaining_minutes: int
    total_seconds: int = 0
    consumed_seconds: int = 0
    remaining_seconds: int = 0
    remaining_hours_display: str = ""
    grace_total_seconds: int = 0
    grace_consumed_seconds: int = 0
    grace_remaining_seconds: int = 0
    grace_remaining_hours_display: str = "0m"
    total_remaining_seconds: int = 0
    total_remaining_hours_display: str = ""
    start_date: date
    expiry_date: date
    status: str


class CustomerHistoryResponse(BaseModel):
    customer: CustomerRead
    individual_bookings: List[CustomerBookingSummaryItem]
    group_bookings: List[CustomerBookingSummaryItem]
    payments: List[CustomerPaymentSummaryItem]
    memberships: List[CustomerMembershipSummaryItem]
    total_allocated_minutes: int
    total_paid_amount: Decimal
