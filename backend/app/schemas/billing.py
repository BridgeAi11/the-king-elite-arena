from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, Field


PaymentMethod = Literal["CASH", "UPI_GPAY"]
PaymentTransactionType = Literal[
    "MEMBERSHIP_PURCHASE",
    "MEMBERSHIP_RENEWAL",
    "BOOKING_PAYMENT",
    "SESSION_EXTRA_CHARGE",
    "OVERTIME",
]


class PaymentCreate(BaseModel):
    customer_id: uuid.UUID
    booking_id: Optional[uuid.UUID] = None
    booking_participant_id: Optional[uuid.UUID] = None
    playing_session_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    invoice_id: Optional[uuid.UUID] = None
    transaction_type: Optional[PaymentTransactionType] = None
    amount: Decimal = Field(..., gt=0)
    payment_method: PaymentMethod
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    verify_now: bool = False
    confirm_upi_received: Optional[bool] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=1000)


class PaymentVerifyRequest(BaseModel):
    upi_transaction_ref: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class PaymentRefundRequest(BaseModel):
    refund_amount: Optional[Decimal] = Field(default=None, gt=0)
    reason: str = Field(..., min_length=3, max_length=500)


class PaymentRead(BaseModel):
    id: uuid.UUID
    receipt_number: str
    idempotency_key: Optional[str] = None
    customer_id: uuid.UUID
    customer_name: str
    customer_code: str
    mobile_number: str
    booking_id: Optional[uuid.UUID] = None
    booking_reference: Optional[str] = None
    booking_participant_id: Optional[uuid.UUID] = None
    playing_session_id: Optional[uuid.UUID] = None
    session_code: Optional[str] = None
    customer_membership_id: Optional[uuid.UUID] = None
    invoice_id: Optional[uuid.UUID] = None
    invoice_number: Optional[str] = None
    amount: Decimal
    transaction_type: str = "BOOKING_PAYMENT"
    payment_method: str
    payment_status: str
    upi_transaction_ref: Optional[str] = None
    upi_verified: bool
    upi_verified_by: Optional[uuid.UUID] = None
    upi_verified_by_name: Optional[str] = None
    upi_verified_at: Optional[datetime] = None
    collected_by: Optional[uuid.UUID] = None
    collected_by_name: Optional[str] = None
    collected_at: datetime
    refund_amount: Decimal
    refund_reason: Optional[str] = None
    refunded_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class InvoiceItemInput(BaseModel):
    item_type: Literal[
        "BOOKING",
        "MEMBERSHIP",
        "SESSION_USAGE",
        "OVERTIME",
        "PENALTY",
        "ADDITIONAL_FEE",
    ] = "ADDITIONAL_FEE"
    description: str = Field(..., min_length=2, max_length=255)
    duration_minutes: Optional[int] = Field(default=None, ge=0)
    quantity: Decimal = Field(default=Decimal("1.00"), gt=0)
    unit_price: Decimal = Field(..., ge=0)


class InvoiceCreate(BaseModel):
    customer_id: uuid.UUID
    booking_id: Optional[uuid.UUID] = None
    playing_session_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    sport_id: Optional[uuid.UUID] = None
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    additional_items: List[InvoiceItemInput] = Field(default_factory=list)
    notes: Optional[str] = Field(default=None, max_length=1000)


class InvoiceItemRead(BaseModel):
    id: uuid.UUID
    item_type: str
    description: str
    duration_minutes: Optional[int] = None
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


class InvoiceRead(BaseModel):
    id: uuid.UUID
    invoice_number: str
    customer_id: uuid.UUID
    customer_name: str
    customer_mobile: str
    booking_id: Optional[uuid.UUID] = None
    playing_session_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    sport_id: Optional[uuid.UUID] = None
    sport_name: Optional[str] = None
    subtotal_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    balance_due: Decimal
    invoice_status: str
    issued_at: datetime
    notes: Optional[str] = None
    items: List[InvoiceItemRead]


class SportRevenueBreakdown(BaseModel):
    sport_name: str
    total_amount: Decimal
    transaction_count: int


class DailyRevenuePoint(BaseModel):
    date: str
    cash_amount: Decimal
    upi_amount: Decimal
    membership_amount: Decimal = Decimal("0.00")
    booking_amount: Decimal = Decimal("0.00")
    total_amount: Decimal


class RevenueReportResponse(BaseModel):
    total_revenue: Decimal
    cash_revenue: Decimal
    upi_revenue: Decimal
    membership_revenue: Decimal
    membership_cash_revenue: Decimal = Decimal("0.00")
    membership_upi_revenue: Decimal = Decimal("0.00")
    membership_transaction_count: int = 0
    booking_session_revenue: Decimal
    booking_cash_revenue: Decimal = Decimal("0.00")
    booking_upi_revenue: Decimal = Decimal("0.00")
    booking_payment_revenue: Decimal = Decimal("0.00")
    session_overtime_revenue: Decimal = Decimal("0.00")
    booking_transaction_count: int = 0
    refunded_total: Decimal
    pending_payments_amount: Decimal
    pending_payments_count: int
    pending_upi_amount: Decimal = Decimal("0.00")
    pending_upi_count: int = 0
    outstanding_booking_amount: Decimal = Decimal("0.00")
    outstanding_booking_count: int = 0
    unpaid_additional_charges_amount: Decimal = Decimal("0.00")
    unpaid_additional_charges_count: int = 0
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    by_sport: List[SportRevenueBreakdown]
    daily_series: List[DailyRevenuePoint]


class MembershipSummaryReport(BaseModel):
    total_memberships: int
    active_count: int
    expiring_soon_count: int
    exhausted_count: int
    expired_count: int
    pending_payment_count: int
    cancelled_count: int
    total_membership_revenue: Decimal


class PaymentSummaryReport(BaseModel):
    todays_collection: Decimal
    today_cash: Decimal
    today_upi: Decimal
    total_paid_amount: Decimal
    total_pending_amount: Decimal
    total_refunded_amount: Decimal
    paid_count: int
    pending_count: int
    failed_count: int
    refunded_count: int
