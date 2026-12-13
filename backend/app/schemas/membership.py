from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MembershipPlanCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    sport_id: uuid.UUID
    price: Decimal = Field(..., ge=0)
    validity_days: int = Field(..., gt=0, le=3650)
    included_hours: Optional[Decimal] = Field(default=None, gt=0)
    included_minutes: Optional[int] = Field(default=None, gt=0)
    grace_hours: Optional[Decimal] = Field(default=None, ge=0)
    grace_minutes: Optional[int] = Field(default=None, ge=0)
    additional_hour_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    description: Optional[str] = Field(default=None, max_length=1000)
    is_active: bool = True
    benefits: List[str] = Field(default_factory=list)
    terms: Optional[str] = Field(default=None, max_length=2000)
    display_order: int = 0
    show_on_website: bool = True

    @model_validator(mode="after")
    def resolve_minutes(self) -> "MembershipPlanCreate":
        if self.included_minutes is None and self.included_hours is None:
            raise ValueError("Provide either included_hours or included_minutes.")
        if self.included_minutes is None and self.included_hours is not None:
            self.included_minutes = int((self.included_hours * Decimal(60)).to_integral_value())
        if self.included_minutes is not None and self.included_minutes <= 0:
            raise ValueError("included_minutes must be positive.")
        if self.grace_minutes is None and self.grace_hours is not None:
            self.grace_minutes = int((self.grace_hours * Decimal(60)).to_integral_value())
        if self.grace_minutes is None:
            self.grace_minutes = 0
        if self.grace_minutes < 0:
            raise ValueError("grace_minutes cannot be negative.")
        return self


class MembershipPlanUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    price: Optional[Decimal] = Field(default=None, ge=0)
    validity_days: Optional[int] = Field(default=None, gt=0, le=3650)
    included_hours: Optional[Decimal] = Field(default=None, gt=0)
    included_minutes: Optional[int] = Field(default=None, gt=0)
    grace_hours: Optional[Decimal] = Field(default=None, ge=0)
    grace_minutes: Optional[int] = Field(default=None, ge=0)
    additional_hour_rate: Optional[Decimal] = Field(default=None, ge=0)
    description: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None
    benefits: Optional[List[str]] = None
    terms: Optional[str] = Field(default=None, max_length=2000)
    display_order: Optional[int] = None
    show_on_website: Optional[bool] = None

    @model_validator(mode="after")
    def resolve_minutes(self) -> "MembershipPlanUpdate":
        if self.included_minutes is None and self.included_hours is not None:
            self.included_minutes = int((self.included_hours * Decimal(60)).to_integral_value())
        if self.grace_minutes is None and self.grace_hours is not None:
            self.grace_minutes = int((self.grace_hours * Decimal(60)).to_integral_value())
        return self


class MembershipPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    sport_id: uuid.UUID
    sport_name: str
    price: Decimal
    validity_days: int
    included_minutes: int
    included_hours: Decimal
    grace_minutes: int = 0
    grace_hours: Decimal = Decimal("0.00")
    total_available_minutes: int = 0
    total_available_hours: Decimal = Decimal("0.00")
    additional_hour_rate: Decimal
    is_active: bool
    description: Optional[str] = None
    benefits: List[str] = Field(default_factory=list)
    terms: Optional[str] = None
    display_order: int = 0
    show_on_website: bool = True
    created_at: datetime
    updated_at: datetime


class MembershipAssignRequest(BaseModel):
    customer_id: uuid.UUID
    plan_id: uuid.UUID
    start_date: Optional[date] = None
    collect_payment: bool = True
    payment_method: Literal["CASH", "UPI_GPAY"] = "CASH"
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    upi_verified: bool = False
    confirm_upi_received: Optional[bool] = None
    aadhaar_number: Optional[str] = Field(default=None, max_length=20)
    aadhaar_consent: bool = False
    aadhaar_purpose: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = Field(default=None, max_length=1000)


class MembershipCancelRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class MembershipTransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_membership_id: uuid.UUID
    playing_session_id: Optional[uuid.UUID] = None
    transaction_type: str
    minutes_delta: int
    balance_before_minutes: int
    balance_after_minutes: int
    seconds_delta: int = 0
    balance_before_seconds: int = 0
    balance_after_seconds: int = 0
    balance_category: Literal["ACTUAL", "GRACE"] = "ACTUAL"
    actual_seconds_delta: int = 0
    grace_seconds_delta: int = 0
    grace_balance_before_seconds: int = 0
    grace_balance_after_seconds: int = 0
    duration_display: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[uuid.UUID] = None
    created_at: datetime


class CustomerMembershipRead(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    customer_code: str
    mobile_number: str
    plan_id: uuid.UUID
    plan_name: str
    plan_price: Decimal
    sport_id: uuid.UUID
    sport_name: str
    total_minutes: int
    reserved_minutes: int
    consumed_minutes: int
    remaining_minutes: int
    total_seconds: int = 0
    reserved_seconds: int = 0
    consumed_seconds: int = 0
    remaining_seconds: int = 0
    grace_total_minutes: int = 0
    grace_consumed_minutes: int = 0
    grace_remaining_minutes: int = 0
    grace_total_seconds: int = 0
    grace_consumed_seconds: int = 0
    grace_remaining_seconds: int = 0
    grace_remaining_hours_display: str = "0m"
    total_available_minutes: int = 0
    total_available_seconds: int = 0
    total_remaining_seconds: int = 0
    total_remaining_hours_display: str = "0m"
    consumed_minutes_decimal: Decimal = Decimal("0.00")
    remaining_minutes_decimal: Decimal = Decimal("0.00")
    remaining_hours_display: str
    purchase_date: datetime
    start_date: date
    expiry_date: date
    payment_status: str
    status: str
    has_aadhaar: bool = False
    aadhaar_masked: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    transactions: List[MembershipTransactionRead] = Field(default_factory=list)
