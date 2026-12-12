from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class BookingParticipantInput(BaseModel):
    customer_id: uuid.UUID
    allocated_minutes: int = Field(..., gt=0, le=1440)
    notes: Optional[str] = Field(default=None, max_length=500)


class BookingPaymentCollectionInput(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    amount: Decimal = Field(..., gt=0)
    payment_method: Literal["CASH", "UPI_GPAY"]
    confirm_cash_collected: bool = False
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    verify_now: bool = False
    confirm_upi_received: Optional[bool] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=1000)


class BookingParticipantPaymentInput(BaseModel):
    customer_id: uuid.UUID
    amount: Decimal = Field(..., gt=0)
    payment_method: Literal["CASH", "UPI_GPAY"]
    confirm_cash_collected: bool = False
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    verify_now: bool = False
    confirm_upi_received: Optional[bool] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=1000)


class BookingCreate(BaseModel):
    primary_customer_id: uuid.UUID
    sport_id: uuid.UUID
    booking_type: Literal["INDIVIDUAL", "GROUP"]
    booking_date: date
    valid_until: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    participants: List[BookingParticipantInput] = Field(..., min_length=1)
    payment: Optional[BookingPaymentCollectionInput] = None
    participant_payments: Optional[List[BookingParticipantPaymentInput]] = None
    covered_by_membership: bool = False
    admin_payment_exception: bool = False
    admin_payment_exception_reason: Optional[str] = Field(default=None, max_length=500)


class BookingParticipantAllowanceUpdate(BaseModel):
    participant_id: uuid.UUID
    allocated_minutes: int = Field(..., gt=0, le=1440)
    notes: Optional[str] = Field(default=None, max_length=500)


class BookingUpdate(BaseModel):
    booking_date: Optional[date] = None
    valid_until: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    participant_updates: Optional[List[BookingParticipantAllowanceUpdate]] = None


class BookingParticipantAdd(BaseModel):
    customer_id: uuid.UUID
    allocated_minutes: int = Field(..., gt=0, le=1440)
    notes: Optional[str] = Field(default=None, max_length=500)


class BookingCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class BookingCustomerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_code: str
    full_name: str
    mobile_number: str
    status: str


class BookingSportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    hourly_rate: Decimal


class BookingParticipantRead(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_code: str
    customer_name: str
    mobile_number: str
    allocated_minutes: int
    consumed_minutes: int
    unit_price: Decimal
    paid_amount: Decimal = Decimal("0.00")
    balance_due: Decimal = Decimal("0.00")
    payment_status: str = "PENDING"
    participant_status: str
    expected_arrival_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime


class BookingRead(BaseModel):
    id: uuid.UUID
    booking_reference: str
    primary_customer_id: uuid.UUID
    primary_customer: BookingCustomerSummary
    sport_id: uuid.UUID
    sport: BookingSportSummary
    booking_type: str
    booking_date: date
    valid_until: Optional[datetime] = None
    total_participants: int
    total_allocated_minutes: int
    total_player_hours: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    balance_due: Decimal = Decimal("0.00")
    pending_upi_amount: Decimal = Decimal("0.00")
    payment_status: str
    booking_status: str
    admin_payment_exception: bool = False
    admin_payment_exception_reason: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[uuid.UUID] = None
    created_by_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    participants: List[BookingParticipantRead]
