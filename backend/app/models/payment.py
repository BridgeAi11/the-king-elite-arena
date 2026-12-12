from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class PaymentSequence(Base):
    """Per-year atomic sequence counter for payment references."""

    __tablename__ = "payment_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class InvoiceSequence(Base):
    """Per-year atomic sequence counter for invoice numbers."""

    __tablename__ = "invoice_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Invoice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable-snapshot billing invoice for bookings, memberships, sessions, and overtime."""

    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("subtotal_amount >= 0", name="invoice_subtotal_non_negative"),
        CheckConstraint("discount_amount >= 0", name="invoice_discount_non_negative"),
        CheckConstraint("total_amount >= 0", name="invoice_total_non_negative"),
        CheckConstraint("paid_amount >= 0", name="invoice_paid_non_negative"),
        CheckConstraint("balance_due >= 0", name="invoice_balance_non_negative"),
        CheckConstraint(
            "invoice_status IN ('DRAFT', 'ISSUED', 'PARTIALLY_PAID', 'PAID', 'VOID')",
            name="invoice_status_valid",
        ),
    )

    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    booking_participant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_participants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    playing_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_membership_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_memberships.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sport_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_mobile_snapshot: Mapped[str] = mapped_column(String(20), nullable=False)
    sport_name_snapshot: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    balance_due: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    invoice_status: Mapped[str] = mapped_column(String(24), nullable=False, default="ISSUED", index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    issued_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    customer = relationship("Customer", foreign_keys=[customer_id])
    items: Mapped[List["InvoiceItem"]] = relationship(
        "InvoiceItem",
        back_populates="invoice",
        cascade="all, delete-orphan",
    )


class InvoiceItem(UUIDPrimaryKeyMixin, Base):
    """Line item belonging to a billing invoice."""

    __tablename__ = "invoice_items"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('BOOKING', 'MEMBERSHIP', 'SESSION_USAGE', 'OVERTIME', 'PENALTY', 'ADDITIONAL_FEE')",
            name="invoice_item_type_valid",
        ),
        CheckConstraint("quantity > 0", name="invoice_item_qty_positive"),
        CheckConstraint("unit_price >= 0", name="invoice_item_unit_price_non_negative"),
        CheckConstraint("line_total >= 0", name="invoice_item_line_total_non_negative"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("1.00"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    invoice: Mapped["Invoice"] = relationship("Invoice", back_populates="items")


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Counter payment record (Cash or GPay/UPI) with verification and refund audit trail."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="payment_amount_non_negative"),
        CheckConstraint("refund_amount >= 0", name="payment_refund_amount_non_negative"),
        CheckConstraint("payment_method IN ('CASH', 'UPI_GPAY')", name="payment_method_valid"),
        CheckConstraint(
            "transaction_type IN ('MEMBERSHIP_PURCHASE', 'MEMBERSHIP_RENEWAL', 'BOOKING_PAYMENT', 'SESSION_EXTRA_CHARGE', 'OVERTIME')",
            name="payment_transaction_type_valid",
        ),
        CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'FAILED', 'REFUNDED', 'CANCELLED')",
            name="payment_status_valid",
        ),
    )

    receipt_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True)
    booking_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    booking_participant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("booking_participants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    playing_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    customer_membership_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_memberships.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    transaction_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="BOOKING_PAYMENT",
        index=True,
    )
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING", index=True)
    upi_transaction_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    upi_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    upi_verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    upi_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    refund_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    refunded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    refunded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    customer = relationship("Customer", foreign_keys=[customer_id])
    collector = relationship("User", foreign_keys=[collected_by])
    verifier = relationship("User", foreign_keys=[upi_verified_by])
