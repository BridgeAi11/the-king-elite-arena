from datetime import date
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Sport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable sport supported by the shared facility (e.g., Badminton, Pickleball)."""

    __tablename__ = "sports"
    __table_args__ = (
        CheckConstraint("hourly_rate >= 0", name="sport_hourly_rate_non_negative"),
        CheckConstraint("overtime_rate_per_hour >= 0", name="sport_overtime_rate_non_negative"),
        CheckConstraint("min_billable_minutes > 0", name="sport_min_billable_positive"),
        CheckConstraint("billing_increment_minutes > 0", name="sport_billing_increment_positive"),
    )

    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    overtime_rate_per_hour: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    min_billable_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    billing_increment_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    membership_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    show_on_website: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    highlights: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)

    capacity: Mapped[Optional["FacilityCapacity"]] = relationship(
        "FacilityCapacity",
        back_populates="sport",
        uselist=False,
    )
    pricing_rules: Mapped[List["PricingRule"]] = relationship("PricingRule", back_populates="sport")


class FacilityCapacity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sport-level shared facility capacity (no court-level assignment)."""

    __tablename__ = "facility_capacity"
    __table_args__ = (
        CheckConstraint("max_players > 0", name="max_players_positive"),
        CheckConstraint("current_occupancy >= 0", name="current_occupancy_non_negative"),
        CheckConstraint("reentry_window_minutes >= 0", name="reentry_window_non_negative"),
        CheckConstraint("session_expiry_hours > 0", name="session_expiry_hours_positive"),
    )

    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    max_players: Mapped[int] = mapped_column(Integer, nullable=False)
    current_occupancy: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    allow_admin_override: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reentry_window_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    session_expiry_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    sport: Mapped["Sport"] = relationship("Sport", back_populates="capacity")


class PricingRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-configurable pricing, billing increment, minimum charge, and overtime rules per sport."""

    __tablename__ = "pricing_rules"
    __table_args__ = (
        CheckConstraint("hourly_rate >= 0", name="rule_hourly_rate_non_negative"),
        CheckConstraint("billing_increment_minutes > 0", name="rule_billing_increment_positive"),
        CheckConstraint("minimum_charge >= 0", name="rule_minimum_charge_non_negative"),
        CheckConstraint("grace_period_minutes >= 0", name="grace_period_non_negative"),
        CheckConstraint("overtime_billing_unit_minutes > 0", name="overtime_unit_positive"),
        CheckConstraint("overtime_rate_per_hour >= 0", name="rule_overtime_rate_non_negative"),
        CheckConstraint("fixed_penalty_amount >= 0", name="fixed_penalty_non_negative"),
    )

    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Standard Pricing")
    hourly_rate: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    billing_increment_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    minimum_charge: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    effective_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    overtime_billing_unit_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    overtime_rate_per_hour: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    fixed_penalty_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    allow_membership_overtime_deduction: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    allow_staff_extension: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    allow_manual_waiver_roles: Mapped[List[str]] = mapped_column(
        JSONType,
        nullable=False,
        default=lambda: ["ADMIN"],
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_on_website: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    public_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sport: Mapped["Sport"] = relationship("Sport", back_populates="pricing_rules")
