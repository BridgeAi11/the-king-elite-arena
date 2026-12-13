"""Add grace hours support to membership plans, customer wallets, and transactions.

Revision ID: 0012_membership_grace_hours
Revises: 0011_user_bootstrap_state
Create Date: 2026-12-13 13:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_membership_grace_hours"
down_revision: Union[str, None] = "0011_user_bootstrap_state"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "membership_plans",
        sa.Column("grace_minutes", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.create_check_constraint(
        "plan_grace_minutes_non_negative",
        "membership_plans",
        "grace_minutes >= 0",
    )

    for col in (
        "grace_total_minutes",
        "grace_consumed_minutes",
        "grace_remaining_minutes",
        "grace_total_seconds",
        "grace_consumed_seconds",
        "grace_remaining_seconds",
    ):
        op.add_column(
            "customer_memberships",
            sa.Column(col, sa.Integer(), nullable=False, server_default=sa.text("0")),
        )

    op.create_check_constraint(
        "membership_grace_total_mins_non_negative",
        "customer_memberships",
        "grace_total_minutes >= 0",
    )
    op.create_check_constraint(
        "membership_grace_consumed_mins_non_negative",
        "customer_memberships",
        "grace_consumed_minutes >= 0",
    )
    op.create_check_constraint(
        "membership_grace_remaining_mins_non_negative",
        "customer_memberships",
        "grace_remaining_minutes >= 0",
    )
    op.create_check_constraint(
        "membership_grace_total_secs_non_negative",
        "customer_memberships",
        "grace_total_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_grace_consumed_secs_non_negative",
        "customer_memberships",
        "grace_consumed_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_grace_remaining_secs_non_negative",
        "customer_memberships",
        "grace_remaining_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_grace_seconds_balance_invariant",
        "customer_memberships",
        "grace_remaining_seconds + grace_consumed_seconds = grace_total_seconds",
    )

    for col in (
        "actual_seconds_delta",
        "grace_seconds_delta",
        "grace_balance_before_seconds",
        "grace_balance_after_seconds",
    ):
        op.add_column(
            "membership_transactions",
            sa.Column(col, sa.Integer(), nullable=False, server_default=sa.text("0")),
        )

    op.execute(
        "UPDATE membership_transactions SET actual_seconds_delta = seconds_delta "
        "WHERE actual_seconds_delta = 0 AND seconds_delta != 0"
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        existing_checks = (
            bind.execute(
                sa.text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'membership_transactions'::regclass "
                    "AND contype = 'c' "
                    "AND pg_get_constraintdef(oid) LIKE '%transaction_type%'"
                )
            )
            .scalars()
            .all()
        )
        for con_name in existing_checks:
            op.execute(
                sa.text(f'ALTER TABLE membership_transactions DROP CONSTRAINT IF EXISTS "{con_name}"')
            )
    else:
        op.drop_constraint("membership_tx_type_valid", "membership_transactions", type_="check")
    op.create_check_constraint(
        "membership_tx_type_valid",
        "membership_transactions",
        "transaction_type IN ('CREDIT_PURCHASE', 'CREDIT_RENEWAL', 'CREDIT_GRACE', 'RESERVE', 'RELEASE', 'DEDUCT_SESSION', 'DEDUCT_GRACE', 'DEDUCT_OVERTIME', 'MANUAL_ADJUSTMENT', 'EXPIRY_FORFEIT')",
    )
    op.create_check_constraint(
        "tx_grace_balance_before_secs_non_negative",
        "membership_transactions",
        "grace_balance_before_seconds >= 0",
    )
    op.create_check_constraint(
        "tx_grace_balance_after_secs_non_negative",
        "membership_transactions",
        "grace_balance_after_seconds >= 0",
    )
    op.create_index(
        "uq_membership_tx_grace_deduct",
        "membership_transactions",
        ["customer_membership_id", "playing_session_id", "transaction_type"],
        unique=True,
        postgresql_where=sa.text(
            "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_GRACE'"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_membership_tx_grace_deduct", table_name="membership_transactions")
    op.drop_constraint(
        "tx_grace_balance_after_secs_non_negative", "membership_transactions", type_="check"
    )
    op.drop_constraint(
        "tx_grace_balance_before_secs_non_negative", "membership_transactions", type_="check"
    )
    op.drop_constraint("membership_tx_type_valid", "membership_transactions", type_="check")
    op.create_check_constraint(
        "membership_tx_type_valid",
        "membership_transactions",
        "transaction_type IN ('CREDIT_PURCHASE', 'CREDIT_RENEWAL', 'RESERVE', 'RELEASE', 'DEDUCT_SESSION', 'DEDUCT_OVERTIME', 'MANUAL_ADJUSTMENT', 'EXPIRY_FORFEIT')",
    )
    for col in (
        "grace_balance_after_seconds",
        "grace_balance_before_seconds",
        "grace_seconds_delta",
        "actual_seconds_delta",
    ):
        op.drop_column("membership_transactions", col)

    op.drop_constraint(
        "membership_grace_seconds_balance_invariant", "customer_memberships", type_="check"
    )
    for name in (
        "membership_grace_remaining_secs_non_negative",
        "membership_grace_consumed_secs_non_negative",
        "membership_grace_total_secs_non_negative",
        "membership_grace_remaining_mins_non_negative",
        "membership_grace_consumed_mins_non_negative",
        "membership_grace_total_mins_non_negative",
    ):
        op.drop_constraint(name, "customer_memberships", type_="check")
    for col in (
        "grace_remaining_seconds",
        "grace_consumed_seconds",
        "grace_total_seconds",
        "grace_remaining_minutes",
        "grace_consumed_minutes",
        "grace_total_minutes",
    ):
        op.drop_column("customer_memberships", col)

    op.drop_constraint("plan_grace_minutes_non_negative", "membership_plans", type_="check")
    op.drop_column("membership_plans", "grace_minutes")
