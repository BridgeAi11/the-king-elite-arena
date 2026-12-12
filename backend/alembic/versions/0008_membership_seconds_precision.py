"""Add second-level balance and ledger columns to customer_memberships and membership_transactions.

Revision ID: 0008_mem_secs_prec
Revises: 0007_booking_part_pay
Create Date: 2026-12-12 09:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_mem_secs_prec"
down_revision: Union[str, None] = "0007_booking_part_pay"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "customer_memberships",
        sa.Column("total_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("reserved_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("consumed_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("remaining_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.execute(
        """
        UPDATE customer_memberships
        SET total_seconds = total_minutes * 60,
            reserved_seconds = reserved_minutes * 60,
            consumed_seconds = consumed_minutes * 60,
            remaining_seconds = remaining_minutes * 60
        """
    )
    op.create_check_constraint(
        "membership_total_secs_non_negative",
        "customer_memberships",
        "total_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_reserved_secs_non_negative",
        "customer_memberships",
        "reserved_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_consumed_secs_non_negative",
        "customer_memberships",
        "consumed_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_remaining_secs_non_negative",
        "customer_memberships",
        "remaining_seconds >= 0",
    )
    op.create_check_constraint(
        "membership_seconds_balance_invariant",
        "customer_memberships",
        "remaining_seconds + consumed_seconds + reserved_seconds = total_seconds",
    )

    op.add_column(
        "membership_transactions",
        sa.Column("seconds_delta", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "membership_transactions",
        sa.Column("balance_before_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "membership_transactions",
        sa.Column("balance_after_seconds", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.execute(
        """
        UPDATE membership_transactions
        SET seconds_delta = minutes_delta * 60,
            balance_before_seconds = balance_before_minutes * 60,
            balance_after_seconds = balance_after_minutes * 60
        """
    )
    op.create_check_constraint(
        "tx_balance_before_secs_non_negative",
        "membership_transactions",
        "balance_before_seconds >= 0",
    )
    op.create_check_constraint(
        "tx_balance_after_secs_non_negative",
        "membership_transactions",
        "balance_after_seconds >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("tx_balance_after_secs_non_negative", "membership_transactions", type_="check")
    op.drop_constraint("tx_balance_before_secs_non_negative", "membership_transactions", type_="check")
    op.drop_column("membership_transactions", "balance_after_seconds")
    op.drop_column("membership_transactions", "balance_before_seconds")
    op.drop_column("membership_transactions", "seconds_delta")

    op.drop_constraint("membership_seconds_balance_invariant", "customer_memberships", type_="check")
    op.drop_constraint("membership_remaining_secs_non_negative", "customer_memberships", type_="check")
    op.drop_constraint("membership_consumed_secs_non_negative", "customer_memberships", type_="check")
    op.drop_constraint("membership_reserved_secs_non_negative", "customer_memberships", type_="check")
    op.drop_constraint("membership_total_secs_non_negative", "customer_memberships", type_="check")
    op.drop_column("customer_memberships", "remaining_seconds")
    op.drop_column("customer_memberships", "consumed_seconds")
    op.drop_column("customer_memberships", "reserved_seconds")
    op.drop_column("customer_memberships", "total_seconds")
