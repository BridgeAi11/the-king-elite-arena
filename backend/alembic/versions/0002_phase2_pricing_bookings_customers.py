"""Phase 2 schema enhancements for customers, sports, pricing rules, and bookings.

Revision ID: 0002_phase2_enhancements
Revises: 0001_initial_schema
Create Date: 2026-11-29 21:38:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_enhancements"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. customers: controlled merge support
    op.add_column(
        "customers",
        sa.Column("merged_into_customer_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_customers_merged_into_id",
        "customers",
        "customers",
        ["merged_into_customer_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 2. sports: minimum billable duration & billing increment
    op.add_column(
        "sports",
        sa.Column("min_billable_minutes", sa.Integer(), nullable=False, server_default="60"),
    )
    op.add_column(
        "sports",
        sa.Column("billing_increment_minutes", sa.Integer(), nullable=False, server_default="30"),
    )
    op.create_check_constraint(
        op.f("ck_sports_sport_min_billable_positive"),
        "sports",
        "min_billable_minutes > 0",
    )
    op.create_check_constraint(
        op.f("ck_sports_sport_billing_increment_positive"),
        "sports",
        "billing_increment_minutes > 0",
    )

    # 3. pricing_rules: per-hour pricing, billing increment, minimum charge, effective dates
    op.add_column(
        "pricing_rules",
        sa.Column("rule_name", sa.String(length=120), nullable=False, server_default="Standard Pricing"),
    )
    op.add_column(
        "pricing_rules",
        sa.Column("hourly_rate", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
    )
    op.add_column(
        "pricing_rules",
        sa.Column("billing_increment_minutes", sa.Integer(), nullable=False, server_default="30"),
    )
    op.add_column(
        "pricing_rules",
        sa.Column("minimum_charge", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
    )
    op.add_column("pricing_rules", sa.Column("effective_from", sa.Date(), nullable=True))
    op.add_column("pricing_rules", sa.Column("effective_to", sa.Date(), nullable=True))
    op.create_check_constraint(
        op.f("ck_pricing_rules_rule_hourly_rate_non_negative"),
        "pricing_rules",
        "hourly_rate >= 0",
    )
    op.create_check_constraint(
        op.f("ck_pricing_rules_rule_billing_increment_positive"),
        "pricing_rules",
        "billing_increment_minutes > 0",
    )
    op.create_check_constraint(
        op.f("ck_pricing_rules_rule_minimum_charge_non_negative"),
        "pricing_rules",
        "minimum_charge >= 0",
    )
    op.create_index("ix_pricing_rules_effective", "pricing_rules", ["sport_id", "is_active", "effective_from", "effective_to"])

    # 4. bookings: total_allocated_minutes + PARTIALLY_STARTED status
    op.add_column(
        "bookings",
        sa.Column("total_allocated_minutes", sa.Integer(), nullable=False, server_default="60"),
    )
    op.create_check_constraint(
        op.f("ck_bookings_total_allocated_minutes_positive"),
        "bookings",
        "total_allocated_minutes > 0",
    )
    op.drop_constraint("ck_bookings_booking_status_valid", "bookings", type_="check")
    op.create_check_constraint(
        op.f("ck_bookings_booking_status_valid"),
        "bookings",
        "booking_status IN ('CONFIRMED', 'PARTIALLY_STARTED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
    )
    op.create_index("ix_bookings_status", "bookings", ["booking_status"])

    # 5. booking_sequences: atomic per-year booking reference sequence
    op.create_table(
        "booking_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="pk_booking_sequences"),
    )


def downgrade() -> None:
    op.drop_table("booking_sequences")
    op.drop_index("ix_bookings_status", table_name="bookings")
    op.drop_constraint(op.f("ck_bookings_booking_status_valid"), "bookings", type_="check")
    op.create_check_constraint(
        "ck_bookings_booking_status_valid",
        "bookings",
        "booking_status IN ('CONFIRMED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
    )
    op.drop_constraint(op.f("ck_bookings_total_allocated_minutes_positive"), "bookings", type_="check")
    op.drop_column("bookings", "total_allocated_minutes")

    op.drop_index("ix_pricing_rules_effective", table_name="pricing_rules")
    op.drop_constraint(op.f("ck_pricing_rules_rule_minimum_charge_non_negative"), "pricing_rules", type_="check")
    op.drop_constraint(op.f("ck_pricing_rules_rule_billing_increment_positive"), "pricing_rules", type_="check")
    op.drop_constraint(op.f("ck_pricing_rules_rule_hourly_rate_non_negative"), "pricing_rules", type_="check")
    op.drop_column("pricing_rules", "effective_to")
    op.drop_column("pricing_rules", "effective_from")
    op.drop_column("pricing_rules", "minimum_charge")
    op.drop_column("pricing_rules", "billing_increment_minutes")
    op.drop_column("pricing_rules", "hourly_rate")
    op.drop_column("pricing_rules", "rule_name")

    op.drop_constraint(op.f("ck_sports_sport_billing_increment_positive"), "sports", type_="check")
    op.drop_constraint(op.f("ck_sports_sport_min_billable_positive"), "sports", type_="check")
    op.drop_column("sports", "billing_increment_minutes")
    op.drop_column("sports", "min_billable_minutes")

    op.drop_constraint("fk_customers_merged_into_id", "customers", type_="foreignkey")
    op.drop_column("customers", "merged_into_customer_id")
