from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class BookingSequence(Base):
    """Per-year atomic sequence counter for concurrent human-readable booking references."""

    __tablename__ = "booking_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Booking(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Shared-facility booking created by Admin/Staff (never tied to a specific court_id)."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("booking_type IN ('INDIVIDUAL', 'GROUP')", name="booking_type_valid"),
        CheckConstraint("total_participants > 0", name="total_participants_positive"),
        CheckConstraint("total_allocated_minutes > 0", name="total_allocated_minutes_positive"),
        CheckConstraint("total_amount >= 0", name="booking_total_amount_non_negative"),
        CheckConstraint("paid_amount >= 0", name="booking_paid_amount_non_negative"),
        CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
            name="booking_payment_status_valid",
        ),
        CheckConstraint(
            "booking_status IN ('CONFIRMED', 'PARTIALLY_STARTED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="booking_status_valid",
        ),
    )

    booking_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    primary_customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    booking_type: Mapped[str] = mapped_column(String(16), nullable=False)
    booking_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_participants: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_allocated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    booking_status: Mapped[str] = mapped_column(String(24), nullable=False, default="CONFIRMED")
    admin_payment_exception: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    admin_payment_exception_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_payment_exception_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    primary_customer = relationship("Customer", foreign_keys=[primary_customer_id])
    sport = relationship("Sport", foreign_keys=[sport_id])
    creator = relationship("User", foreign_keys=[created_by])
    participants: Mapped[List["BookingParticipant"]] = relationship(
        "BookingParticipant",
        back_populates="booking",
        cascade="all, delete-orphan",
    )


class BookingParticipant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual participant within an individual or group booking with their own allowance."""

    __tablename__ = "booking_participants"
    __table_args__ = (
        UniqueConstraint("booking_id", "customer_id", name="uq_booking_participant_customer"),
        CheckConstraint("allocated_minutes > 0", name="allocated_minutes_positive"),
        CheckConstraint("consumed_minutes >= 0", name="participant_consumed_minutes_non_negative"),
        CheckConstraint("unit_price >= 0", name="participant_unit_price_non_negative"),
        CheckConstraint("paid_amount >= 0", name="participant_paid_amount_non_negative"),
        CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
            name="participant_payment_status_valid",
        ),
        CheckConstraint(
            "participant_status IN ('PENDING', 'CHECKED_IN', 'COMPLETED', 'CANCELLED')",
            name="participant_status_valid",
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    allocated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    consumed_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    participant_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    expected_arrival_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    booking: Mapped["Booking"] = relationship("Booking", back_populates="participants")
    customer = relationship("Customer", foreign_keys=[customer_id])
