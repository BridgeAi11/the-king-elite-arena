from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class SessionSequence(Base):
    """Per-year atomic sequence counter for concurrent playing session codes."""

    __tablename__ = "session_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PlayingSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Independent per-player playing session driven by authoritative UTC server timestamps."""

    __tablename__ = "playing_sessions"
    __table_args__ = (
        CheckConstraint("allowed_minutes > 0", name="session_allowed_minutes_positive"),
        CheckConstraint("consumed_minutes >= 0", name="session_consumed_minutes_non_negative"),
        CheckConstraint("overtime_minutes >= 0", name="session_overtime_minutes_non_negative"),
        CheckConstraint("total_paused_seconds >= 0", name="session_paused_seconds_non_negative"),
        CheckConstraint("accumulated_active_seconds >= 0", name="session_accumulated_seconds_non_negative"),
        CheckConstraint("additional_charge >= 0", name="session_additional_charge_non_negative"),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="session_checkout_after_checkin",
        ),
        CheckConstraint(
            "session_status IN ('NOT_STARTED', 'ACTIVE', 'PAUSED', 'COMPLETED', 'OVERTIME', 'CANCELLED')",
            name="session_status_valid",
        ),
        Index(
            "uq_active_session_per_customer",
            "customer_id",
            unique=True,
            postgresql_where=text("session_status IN ('ACTIVE', 'PAUSED', 'OVERTIME')"),
            sqlite_where=text("session_status IN ('ACTIVE', 'PAUSED', 'OVERTIME')"),
        ),
    )

    session_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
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
    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    customer_membership_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_memberships.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    check_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    expected_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    check_out_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_resumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_paused_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accumulated_active_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    allowed_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    consumed_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overtime_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    additional_charge: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    session_status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE", index=True)
    capacity_override_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    capacity_override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_in_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    checked_out_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    customer = relationship("Customer", foreign_keys=[customer_id])
    booking = relationship("Booking", foreign_keys=[booking_id])
    booking_participant = relationship("BookingParticipant", foreign_keys=[booking_participant_id])
    sport = relationship("Sport", foreign_keys=[sport_id])


class AttendanceEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable biometric and manual attendance verification audit trail."""

    __tablename__ = "attendance_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('CHECK_IN', 'CHECK_OUT', 'PAUSE', 'RESUME', 'BIOMETRIC_REGISTER', 'BIOMETRIC_VERIFY_SUCCESS', 'BIOMETRIC_VERIFY_FAIL', 'MANUAL_CORRECTION', 'ADMIN_OVERRIDE')",
            name="attendance_event_type_valid",
        ),
        CheckConstraint(
            "verification_mode IN ('BIOMETRIC', 'MANUAL_STAFF', 'ADMIN_OVERRIDE')",
            name="attendance_verification_mode_valid",
        ),
    )

    playing_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    biometric_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("biometrics.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    verification_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    device_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column("metadata", JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    customer = relationship("Customer", foreign_keys=[customer_id])
    session = relationship("PlayingSession", foreign_keys=[playing_session_id])
    recorder = relationship("User", foreign_keys=[recorded_by])


class SessionCharge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Overtime, penalty, or extension charges associated with a playing session."""

    __tablename__ = "session_charges"
    __table_args__ = (
        CheckConstraint("charge_type IN ('OVERTIME', 'PENALTY', 'EXTENSION')", name="charge_type_valid"),
        CheckConstraint("minutes_billed >= 0", name="charge_minutes_non_negative"),
        CheckConstraint("amount >= 0", name="charge_amount_non_negative"),
        CheckConstraint("waived_amount >= 0", name="charge_waived_non_negative"),
        CheckConstraint(
            "settlement_method IN ('PENDING', 'CASH', 'UPI_GPAY', 'MEMBERSHIP_DEDUCTION', 'WAIVED')",
            name="charge_settlement_method_valid",
        ),
    )

    playing_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    charge_type: Mapped[str] = mapped_column(String(24), nullable=False)
    minutes_billed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    waived_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    settlement_method: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    payment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
    )
    waived_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    waiver_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class SessionExtension(UUIDPrimaryKeyMixin, Base):
    """History of staff/admin approved session time extensions."""

    __tablename__ = "session_extensions"
    __table_args__ = (
        CheckConstraint("added_minutes > 0", name="extension_added_minutes_positive"),
        CheckConstraint("charge_amount >= 0", name="extension_charge_non_negative"),
    )

    playing_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    added_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_expected_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    new_expected_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    charge_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
