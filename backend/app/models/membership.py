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


class MembershipPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-configurable sport-specific membership plan."""

    __tablename__ = "membership_plans"
    __table_args__ = (
        CheckConstraint("price >= 0", name="plan_price_non_negative"),
        CheckConstraint("validity_days > 0", name="plan_validity_days_positive"),
        CheckConstraint("included_minutes > 0", name="plan_included_minutes_positive"),
        CheckConstraint("grace_minutes >= 0", name="plan_grace_minutes_non_negative"),
        CheckConstraint("additional_hour_rate >= 0", name="plan_additional_hour_rate_non_negative"),
    )

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    validity_days: Mapped[int] = mapped_column(Integer, nullable=False)
    included_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    additional_hour_rate: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    benefits: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)
    terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    show_on_website: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    sport = relationship("Sport", foreign_keys=[sport_id])


class CustomerMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual customer membership wallet (never shared automatically across customers)."""

    __tablename__ = "customer_memberships"
    __table_args__ = (
        CheckConstraint("total_minutes >= 0", name="membership_total_non_negative"),
        CheckConstraint("reserved_minutes >= 0", name="membership_reserved_non_negative"),
        CheckConstraint("consumed_minutes >= 0", name="membership_consumed_non_negative"),
        CheckConstraint("remaining_minutes >= 0", name="membership_remaining_non_negative"),
        CheckConstraint("total_seconds >= 0", name="membership_total_secs_non_negative"),
        CheckConstraint("reserved_seconds >= 0", name="membership_reserved_secs_non_negative"),
        CheckConstraint("consumed_seconds >= 0", name="membership_consumed_secs_non_negative"),
        CheckConstraint("remaining_seconds >= 0", name="membership_remaining_secs_non_negative"),
        CheckConstraint("grace_total_minutes >= 0", name="membership_grace_total_mins_non_negative"),
        CheckConstraint("grace_consumed_minutes >= 0", name="membership_grace_consumed_mins_non_negative"),
        CheckConstraint("grace_remaining_minutes >= 0", name="membership_grace_remaining_mins_non_negative"),
        CheckConstraint("grace_total_seconds >= 0", name="membership_grace_total_secs_non_negative"),
        CheckConstraint("grace_consumed_seconds >= 0", name="membership_grace_consumed_secs_non_negative"),
        CheckConstraint("grace_remaining_seconds >= 0", name="membership_grace_remaining_secs_non_negative"),
        CheckConstraint(
            "grace_remaining_seconds + grace_consumed_seconds = grace_total_seconds",
            name="membership_grace_seconds_balance_invariant",
        ),
        CheckConstraint("plan_price_snapshot >= 0", name="membership_price_snapshot_non_negative"),
        CheckConstraint(
            "remaining_minutes + consumed_minutes + reserved_minutes = total_minutes",
            name="membership_balance_invariant",
        ),
        CheckConstraint(
            "remaining_seconds + consumed_seconds + reserved_seconds = total_seconds",
            name="membership_seconds_balance_invariant",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'EXPIRED', 'EXHAUSTED', 'CANCELLED', 'PENDING_PAYMENT')",
            name="membership_status_valid",
        ),
        CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'FAILED', 'REFUNDED', 'CANCELLED')",
            name="membership_payment_status_valid",
        ),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("membership_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sport_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    plan_price_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    total_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consumed_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remaining_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    total_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consumed_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remaining_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grace_total_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_consumed_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_remaining_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_total_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_consumed_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_remaining_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    purchase_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="PAID")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    purchased_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    customer = relationship("Customer", foreign_keys=[customer_id])
    plan = relationship("MembershipPlan", foreign_keys=[plan_id])
    sport = relationship("Sport", foreign_keys=[sport_id])
    transactions: Mapped[List["MembershipTransaction"]] = relationship(
        "MembershipTransaction",
        back_populates="customer_membership",
        order_by="MembershipTransaction.created_at.desc()",
    )


class MembershipTransaction(UUIDPrimaryKeyMixin, Base):
    """Immutable ledger recording every change to a customer membership wallet."""

    __tablename__ = "membership_transactions"
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('CREDIT_PURCHASE', 'CREDIT_RENEWAL', 'CREDIT_GRACE', 'RESERVE', 'RELEASE', 'DEDUCT_SESSION', 'DEDUCT_GRACE', 'DEDUCT_OVERTIME', 'MANUAL_ADJUSTMENT', 'EXPIRY_FORFEIT')",
            name="membership_tx_type_valid",
        ),
        CheckConstraint("balance_before_minutes >= 0", name="tx_balance_before_non_negative"),
        CheckConstraint("balance_after_minutes >= 0", name="tx_balance_after_non_negative"),
        CheckConstraint("balance_before_seconds >= 0", name="tx_balance_before_secs_non_negative"),
        CheckConstraint("balance_after_seconds >= 0", name="tx_balance_after_secs_non_negative"),
        CheckConstraint("grace_balance_before_seconds >= 0", name="tx_grace_balance_before_secs_non_negative"),
        CheckConstraint("grace_balance_after_seconds >= 0", name="tx_grace_balance_after_secs_non_negative"),
        Index(
            "uq_membership_tx_session_deduct",
            "customer_membership_id",
            "playing_session_id",
            "transaction_type",
            unique=True,
            postgresql_where=text(
                "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_SESSION'"
            ),
            sqlite_where=text(
                "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_SESSION'"
            ),
        ),
        Index(
            "uq_membership_tx_grace_deduct",
            "customer_membership_id",
            "playing_session_id",
            "transaction_type",
            unique=True,
            postgresql_where=text(
                "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_GRACE'"
            ),
            sqlite_where=text(
                "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_GRACE'"
            ),
        ),
    )

    customer_membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_memberships.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    playing_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    minutes_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_before_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    seconds_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balance_before_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balance_after_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_seconds_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_seconds_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_balance_before_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    grace_balance_after_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )

    customer_membership: Mapped["CustomerMembership"] = relationship(
        "CustomerMembership",
        back_populates="transactions",
    )
