"""Initial normalized PostgreSQL schema for all 19 sports facility tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-29 20:55:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. roles
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("permissions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    # 2. users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_users_role_id_roles", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role_id", "users", ["role_id"], unique=False)

    # 3. customers
    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_code", sa.String(length=32), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("mobile_number", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("registration_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("biometric_status", sa.String(length=32), nullable=False),
        sa.Column("non_biometric_consent", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "biometric_status IN ('NOT_REGISTERED', 'ACTIVE', 'CONSENT_NON_BIOMETRIC', 'REVOKED')",
            name="ck_customers_biometric_status_valid",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')",
            name="ck_customers_customer_status_valid",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_customers_created_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_customers"),
        sa.UniqueConstraint("customer_code", name="uq_customers_customer_code"),
        sa.UniqueConstraint("mobile_number", name="uq_customers_mobile_number"),
    )
    op.create_index("ix_customers_customer_code", "customers", ["customer_code"], unique=True)
    op.create_index("ix_customers_full_name", "customers", ["full_name"], unique=False)
    op.create_index("ix_customers_mobile_number", "customers", ["mobile_number"], unique=True)

    # 4. sports
    op.create_table(
        "sports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hourly_rate", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("overtime_rate_per_hour", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("membership_eligible", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("hourly_rate >= 0", name="ck_sports_sport_hourly_rate_non_negative"),
        sa.CheckConstraint("overtime_rate_per_hour >= 0", name="ck_sports_sport_overtime_rate_non_negative"),
        sa.PrimaryKeyConstraint("id", name="pk_sports"),
        sa.UniqueConstraint("name", name="uq_sports_name"),
        sa.UniqueConstraint("slug", name="uq_sports_slug"),
    )
    op.create_index("ix_sports_slug", "sports", ["slug"], unique=True)

    # 5. facility_capacity
    op.create_table(
        "facility_capacity",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("max_players", sa.Integer(), nullable=False),
        sa.Column("allow_admin_override", sa.Boolean(), nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("max_players > 0", name="ck_facility_capacity_max_players_positive"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_facility_capacity_sport_id_sports", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name="fk_facility_capacity_updated_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_facility_capacity"),
        sa.UniqueConstraint("sport_id", name="uq_facility_capacity_sport_id"),
    )

    # 6. pricing_rules
    op.create_table(
        "pricing_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grace_period_minutes", sa.Integer(), nullable=False),
        sa.Column("overtime_billing_unit_minutes", sa.Integer(), nullable=False),
        sa.Column("overtime_rate_per_hour", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("fixed_penalty_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("allow_membership_overtime_deduction", sa.Boolean(), nullable=False),
        sa.Column("allow_staff_extension", sa.Boolean(), nullable=False),
        sa.Column("allow_manual_waiver_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("grace_period_minutes >= 0", name="ck_pricing_rules_grace_period_non_negative"),
        sa.CheckConstraint("overtime_billing_unit_minutes > 0", name="ck_pricing_rules_overtime_unit_positive"),
        sa.CheckConstraint("overtime_rate_per_hour >= 0", name="ck_pricing_rules_rule_overtime_rate_non_negative"),
        sa.CheckConstraint("fixed_penalty_amount >= 0", name="ck_pricing_rules_fixed_penalty_non_negative"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_pricing_rules_sport_id_sports", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_pricing_rules"),
    )
    op.create_index("ix_pricing_rules_sport_id", "pricing_rules", ["sport_id"], unique=False)

    # 7. bookings (no court_id - shared facility model)
    op.create_table(
        "bookings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_reference", sa.String(length=32), nullable=False),
        sa.Column("primary_customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_type", sa.String(length=16), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_participants", sa.Integer(), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("payment_status", sa.String(length=24), nullable=False),
        sa.Column("booking_status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("booking_type IN ('INDIVIDUAL', 'GROUP')", name="ck_bookings_booking_type_valid"),
        sa.CheckConstraint("total_participants > 0", name="ck_bookings_total_participants_positive"),
        sa.CheckConstraint("total_amount >= 0", name="ck_bookings_booking_total_amount_non_negative"),
        sa.CheckConstraint("paid_amount >= 0", name="ck_bookings_booking_paid_amount_non_negative"),
        sa.CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
            name="ck_bookings_booking_payment_status_valid",
        ),
        sa.CheckConstraint(
            "booking_status IN ('CONFIRMED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_bookings_booking_status_valid",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_bookings_created_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["primary_customer_id"], ["customers.id"], name="fk_bookings_primary_customer_id_customers", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_bookings_sport_id_sports", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.UniqueConstraint("booking_reference", name="uq_bookings_booking_reference"),
    )
    op.create_index("ix_bookings_booking_date", "bookings", ["booking_date"], unique=False)
    op.create_index("ix_bookings_booking_reference", "bookings", ["booking_reference"], unique=True)
    op.create_index("ix_bookings_primary_customer_id", "bookings", ["primary_customer_id"], unique=False)
    op.create_index("ix_bookings_sport_id", "bookings", ["sport_id"], unique=False)

    # 8. booking_participants
    op.create_table(
        "booking_participants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("allocated_minutes", sa.Integer(), nullable=False),
        sa.Column("consumed_minutes", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("participant_status", sa.String(length=24), nullable=False),
        sa.Column("expected_arrival_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("allocated_minutes > 0", name="ck_booking_participants_allocated_minutes_positive"),
        sa.CheckConstraint("consumed_minutes >= 0", name="ck_booking_participants_participant_consumed_minutes_non_negative"),
        sa.CheckConstraint("unit_price >= 0", name="ck_booking_participants_participant_unit_price_non_negative"),
        sa.CheckConstraint(
            "participant_status IN ('PENDING', 'CHECKED_IN', 'COMPLETED', 'CANCELLED')",
            name="ck_booking_participants_participant_status_valid",
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], name="fk_booking_participants_booking_id_bookings", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_booking_participants_customer_id_customers", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_booking_participants"),
        sa.UniqueConstraint("booking_id", "customer_id", name="uq_booking_participant_customer"),
    )
    op.create_index("ix_booking_participants_booking_id", "booking_participants", ["booking_id"], unique=False)
    op.create_index("ix_booking_participants_customer_id", "booking_participants", ["customer_id"], unique=False)

    # 9. biometrics (no raw fingerprint images)
    op.create_table(
        "biometrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("device_id", sa.String(length=100), nullable=True),
        sa.Column("template_reference", sa.String(length=255), nullable=False),
        sa.Column("template_hash", sa.String(length=255), nullable=True),
        sa.Column("finger_label", sa.String(length=32), nullable=True),
        sa.Column("consent_given", sa.Boolean(), nullable=False),
        sa.Column("consent_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("registered_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "consent_type IN ('BIOMETRIC', 'NON_BIOMETRIC_ALTERNATIVE')",
            name="ck_biometrics_consent_type_valid",
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'REVOKED')", name="ck_biometrics_biometric_record_status_valid"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_biometrics_customer_id_customers", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registered_by"], ["users.id"], name="fk_biometrics_registered_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_biometrics"),
        sa.UniqueConstraint("template_reference", name="uq_biometrics_template_reference"),
    )
    op.create_index("ix_biometrics_customer_id", "biometrics", ["customer_id"], unique=False)

    # 10. membership_plans
    op.create_table(
        "membership_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=False),
        sa.Column("included_minutes", sa.Integer(), nullable=False),
        sa.Column("additional_hour_rate", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("price >= 0", name="ck_membership_plans_plan_price_non_negative"),
        sa.CheckConstraint("validity_days > 0", name="ck_membership_plans_plan_validity_days_positive"),
        sa.CheckConstraint("included_minutes > 0", name="ck_membership_plans_plan_included_minutes_positive"),
        sa.CheckConstraint("additional_hour_rate >= 0", name="ck_membership_plans_plan_additional_hour_rate_non_negative"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_membership_plans_created_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_membership_plans_sport_id_sports", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_membership_plans"),
        sa.UniqueConstraint("name", name="uq_membership_plans_name"),
    )
    op.create_index("ix_membership_plans_sport_id", "membership_plans", ["sport_id"], unique=False)

    # 11. customer_memberships
    op.create_table(
        "customer_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("total_minutes", sa.Integer(), nullable=False),
        sa.Column("reserved_minutes", sa.Integer(), nullable=False),
        sa.Column("consumed_minutes", sa.Integer(), nullable=False),
        sa.Column("remaining_minutes", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("purchased_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_minutes >= 0", name="ck_customer_memberships_membership_total_non_negative"),
        sa.CheckConstraint("reserved_minutes >= 0", name="ck_customer_memberships_membership_reserved_non_negative"),
        sa.CheckConstraint("consumed_minutes >= 0", name="ck_customer_memberships_membership_consumed_non_negative"),
        sa.CheckConstraint("remaining_minutes >= 0", name="ck_customer_memberships_membership_remaining_non_negative"),
        sa.CheckConstraint(
            "remaining_minutes + consumed_minutes + reserved_minutes = total_minutes",
            name="ck_customer_memberships_membership_balance_invariant",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'EXPIRED', 'EXHAUSTED', 'CANCELLED')",
            name="ck_customer_memberships_membership_status_valid",
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_customer_memberships_customer_id_customers", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["plan_id"], ["membership_plans.id"], name="fk_customer_memberships_plan_id_membership_plans", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["purchased_by"], ["users.id"], name="fk_customer_memberships_purchased_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_customer_memberships_sport_id_sports", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_customer_memberships"),
    )
    op.create_index("ix_customer_memberships_customer_id", "customer_memberships", ["customer_id"], unique=False)
    op.create_index("ix_customer_memberships_expiry_date", "customer_memberships", ["expiry_date"], unique=False)
    op.create_index("ix_customer_memberships_plan_id", "customer_memberships", ["plan_id"], unique=False)
    op.create_index("ix_customer_memberships_sport_id", "customer_memberships", ["sport_id"], unique=False)

    # 12. playing_sessions
    op.create_table(
        "playing_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_code", sa.String(length=32), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_participant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("check_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expected_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("check_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_paused_seconds", sa.Integer(), nullable=False),
        sa.Column("allowed_minutes", sa.Integer(), nullable=False),
        sa.Column("consumed_minutes", sa.Integer(), nullable=False),
        sa.Column("overtime_minutes", sa.Integer(), nullable=False),
        sa.Column("additional_charge", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("session_status", sa.String(length=24), nullable=False),
        sa.Column("capacity_override_used", sa.Boolean(), nullable=False),
        sa.Column("capacity_override_reason", sa.Text(), nullable=True),
        sa.Column("checked_in_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("checked_out_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("allowed_minutes > 0", name="ck_playing_sessions_session_allowed_minutes_positive"),
        sa.CheckConstraint("consumed_minutes >= 0", name="ck_playing_sessions_session_consumed_minutes_non_negative"),
        sa.CheckConstraint("overtime_minutes >= 0", name="ck_playing_sessions_session_overtime_minutes_non_negative"),
        sa.CheckConstraint("total_paused_seconds >= 0", name="ck_playing_sessions_session_paused_seconds_non_negative"),
        sa.CheckConstraint("additional_charge >= 0", name="ck_playing_sessions_session_additional_charge_non_negative"),
        sa.CheckConstraint(
            "session_status IN ('ACTIVE', 'PAUSED', 'COMPLETED', 'CANCELLED')",
            name="ck_playing_sessions_session_status_valid",
        ),
        sa.ForeignKeyConstraint(["booking_participant_id"], ["booking_participants.id"], name="fk_playing_sessions_participant_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["checked_in_by"], ["users.id"], name="fk_playing_sessions_checked_in_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["checked_out_by"], ["users.id"], name="fk_playing_sessions_checked_out_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_playing_sessions_customer_id_customers", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_membership_id"], ["customer_memberships.id"], name="fk_playing_sessions_membership_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_playing_sessions_sport_id_sports", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_playing_sessions"),
        sa.UniqueConstraint("session_code", name="uq_playing_sessions_session_code"),
    )
    op.create_index("ix_playing_sessions_booking_participant_id", "playing_sessions", ["booking_participant_id"], unique=False)
    op.create_index("ix_playing_sessions_customer_id", "playing_sessions", ["customer_id"], unique=False)
    op.create_index("ix_playing_sessions_customer_membership_id", "playing_sessions", ["customer_membership_id"], unique=False)
    op.create_index("ix_playing_sessions_session_code", "playing_sessions", ["session_code"], unique=True)
    op.create_index("ix_playing_sessions_session_status", "playing_sessions", ["session_status"], unique=False)
    op.create_index("ix_playing_sessions_sport_id", "playing_sessions", ["sport_id"], unique=False)
    op.create_index(
        "uq_active_session_per_customer",
        "playing_sessions",
        ["customer_id"],
        unique=True,
        postgresql_where=sa.text("session_status IN ('ACTIVE', 'PAUSED')"),
    )

    # 13. membership_transactions
    op.create_table(
        "membership_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("minutes_delta", sa.Integer(), nullable=False),
        sa.Column("balance_before_minutes", sa.Integer(), nullable=False),
        sa.Column("balance_after_minutes", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "transaction_type IN ('CREDIT_PURCHASE', 'CREDIT_RENEWAL', 'RESERVE', 'RELEASE', 'DEDUCT_SESSION', 'DEDUCT_OVERTIME', 'MANUAL_ADJUSTMENT', 'EXPIRY_FORFEIT')",
            name="ck_membership_transactions_membership_tx_type_valid",
        ),
        sa.CheckConstraint("balance_before_minutes >= 0", name="ck_membership_transactions_tx_balance_before_non_negative"),
        sa.CheckConstraint("balance_after_minutes >= 0", name="ck_membership_transactions_tx_balance_after_non_negative"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_membership_tx_created_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_membership_id"], ["customer_memberships.id"], name="fk_membership_tx_membership_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], name="fk_membership_tx_session_id", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_membership_transactions"),
    )
    op.create_index("ix_membership_transactions_customer_membership_id", "membership_transactions", ["customer_membership_id"], unique=False)
    op.create_index("ix_membership_transactions_playing_session_id", "membership_transactions", ["playing_session_id"], unique=False)

    # 14. attendance_events
    op.create_table(
        "attendance_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("biometric_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("verification_mode", sa.String(length=32), nullable=False),
        sa.Column("device_id", sa.String(length=100), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("recorded_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('CHECK_IN', 'CHECK_OUT', 'PAUSE', 'RESUME', 'BIOMETRIC_REGISTER', 'BIOMETRIC_VERIFY_SUCCESS', 'BIOMETRIC_VERIFY_FAIL', 'MANUAL_CORRECTION')",
            name="ck_attendance_events_attendance_event_type_valid",
        ),
        sa.CheckConstraint(
            "verification_mode IN ('BIOMETRIC', 'MANUAL_STAFF', 'ADMIN_OVERRIDE')",
            name="ck_attendance_events_attendance_verification_mode_valid",
        ),
        sa.ForeignKeyConstraint(["biometric_id"], ["biometrics.id"], name="fk_attendance_events_biometric_id_biometrics", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_attendance_events_customer_id_customers", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], name="fk_attendance_events_playing_session_id_playing_sessions", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], name="fk_attendance_events_recorded_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_events"),
    )
    op.create_index("ix_attendance_events_customer_id", "attendance_events", ["customer_id"], unique=False)
    op.create_index("ix_attendance_events_playing_session_id", "attendance_events", ["playing_session_id"], unique=False)

    # 15. payments
    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("receipt_number", sa.String(length=40), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("payment_status", sa.String(length=24), nullable=False),
        sa.Column("upi_transaction_ref", sa.String(length=120), nullable=True),
        sa.Column("upi_verified", sa.Boolean(), nullable=False),
        sa.Column("upi_verified_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("upi_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refund_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("refund_reason", sa.Text(), nullable=True),
        sa.Column("refunded_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("refunded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount >= 0", name="ck_payments_payment_amount_non_negative"),
        sa.CheckConstraint("refund_amount >= 0", name="ck_payments_payment_refund_amount_non_negative"),
        sa.CheckConstraint("payment_method IN ('CASH', 'UPI_GPAY')", name="ck_payments_payment_method_valid"),
        sa.CheckConstraint(
            "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
            name="ck_payments_payment_status_valid",
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], name="fk_payments_booking_id_bookings", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["collected_by"], ["users.id"], name="fk_payments_collected_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_payments_customer_id_customers", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_membership_id"], ["customer_memberships.id"], name="fk_payments_customer_membership_id_customer_memberships", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["refunded_by"], ["users.id"], name="fk_payments_refunded_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["upi_verified_by"], ["users.id"], name="fk_payments_upi_verified_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
        sa.UniqueConstraint("receipt_number", name="uq_payments_receipt_number"),
    )
    op.create_index("ix_payments_booking_id", "payments", ["booking_id"], unique=False)
    op.create_index("ix_payments_customer_id", "payments", ["customer_id"], unique=False)
    op.create_index("ix_payments_customer_membership_id", "payments", ["customer_membership_id"], unique=False)
    op.create_index("ix_payments_receipt_number", "payments", ["receipt_number"], unique=True)

    # 16. session_charges
    op.create_table(
        "session_charges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("charge_type", sa.String(length=24), nullable=False),
        sa.Column("minutes_billed", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("waived_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("settlement_method", sa.String(length=32), nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("waived_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("waiver_reason", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("charge_type IN ('OVERTIME', 'PENALTY', 'EXTENSION')", name="ck_session_charges_charge_type_valid"),
        sa.CheckConstraint("minutes_billed >= 0", name="ck_session_charges_charge_minutes_non_negative"),
        sa.CheckConstraint("amount >= 0", name="ck_session_charges_charge_amount_non_negative"),
        sa.CheckConstraint("waived_amount >= 0", name="ck_session_charges_charge_waived_non_negative"),
        sa.CheckConstraint(
            "settlement_method IN ('PENDING', 'CASH', 'UPI_GPAY', 'MEMBERSHIP_DEDUCTION', 'WAIVED')",
            name="ck_session_charges_charge_settlement_method_valid",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_session_charges_created_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_session_charges_customer_id_customers", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], name="fk_session_charges_payment_id_payments", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], name="fk_session_charges_playing_session_id_playing_sessions", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["waived_by"], ["users.id"], name="fk_session_charges_waived_by_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_session_charges"),
    )
    op.create_index("ix_session_charges_customer_id", "session_charges", ["customer_id"], unique=False)
    op.create_index("ix_session_charges_playing_session_id", "session_charges", ["playing_session_id"], unique=False)

    # 17. session_extensions
    op.create_table(
        "session_extensions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("added_minutes", sa.Integer(), nullable=False),
        sa.Column("previous_expected_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("new_expected_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("charge_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("added_minutes > 0", name="ck_session_extensions_extension_added_minutes_positive"),
        sa.CheckConstraint("charge_amount >= 0", name="ck_session_extensions_extension_charge_non_negative"),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_session_extensions_approved_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], name="fk_session_extensions_playing_session_id_playing_sessions", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_session_extensions"),
    )
    op.create_index("ix_session_extensions_playing_session_id", "session_extensions", ["playing_session_id"], unique=False)

    # 18. notifications
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("recipient_phone", sa.String(length=20), nullable=False),
        sa.Column("message_body", sa.Text(), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("provider_message_id", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("channel IN ('SMS', 'WHATSAPP')", name="ck_notifications_notification_channel_valid"),
        sa.CheckConstraint("status IN ('QUEUED', 'SENT', 'FAILED')", name="ck_notifications_notification_status_valid"),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], name="fk_notifications_booking_id_bookings", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_notifications_customer_id_customers", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
    )
    op.create_index("ix_notifications_booking_id", "notifications", ["booking_id"], unique=False)
    op.create_index("ix_notifications_customer_id", "notifications", ["customer_id"], unique=False)

    # 19. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_role", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_audit_logs_actor_user_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
    op.create_index("ix_audit_logs_actor_user_id", "audit_logs", ["actor_user_id"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)
    op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"], unique=False)
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"], unique=False)


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("notifications")
    op.drop_table("session_extensions")
    op.drop_table("session_charges")
    op.drop_table("payments")
    op.drop_table("attendance_events")
    op.drop_table("membership_transactions")
    op.drop_table("playing_sessions")
    op.drop_table("customer_memberships")
    op.drop_table("membership_plans")
    op.drop_table("biometrics")
    op.drop_table("booking_participants")
    op.drop_table("bookings")
    op.drop_table("pricing_rules")
    op.drop_table("facility_capacity")
    op.drop_table("sports")
    op.drop_table("customers")
    op.drop_table("users")
    op.drop_table("roles")
