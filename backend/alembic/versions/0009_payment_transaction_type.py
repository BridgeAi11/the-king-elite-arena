"""Add explicit transaction_type column to payments table and backfill existing rows.

Revision ID: 0009_payment_tx_type
Revises: 0008_mem_secs_prec
Create Date: 2026-12-12 12:15:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_payment_tx_type"
down_revision: Union[str, None] = "0008_mem_secs_prec"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column(
            "transaction_type",
            sa.String(length=32),
            nullable=False,
            server_default="BOOKING_PAYMENT",
        ),
    )
    op.create_index("ix_payments_transaction_type", "payments", ["transaction_type"], unique=False)

    # Backfill transaction_type deterministically from FK links
    op.execute(
        """
        UPDATE payments
        SET transaction_type = 'MEMBERSHIP_PURCHASE'
        WHERE customer_membership_id IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE payments
        SET transaction_type = 'OVERTIME'
        WHERE playing_session_id IS NOT NULL
          AND customer_membership_id IS NULL
          AND EXISTS (
              SELECT 1 FROM playing_sessions ps
              WHERE ps.id = payments.playing_session_id
                AND ps.overtime_minutes > 0
          )
        """
    )
    op.execute(
        """
        UPDATE payments
        SET transaction_type = 'SESSION_EXTRA_CHARGE'
        WHERE playing_session_id IS NOT NULL
          AND customer_membership_id IS NULL
          AND transaction_type = 'BOOKING_PAYMENT'
        """
    )
    op.execute(
        """
        UPDATE payments
        SET transaction_type = 'MEMBERSHIP_PURCHASE'
        WHERE invoice_id IS NOT NULL
          AND customer_membership_id IS NULL
          AND playing_session_id IS NULL
          AND booking_id IS NULL
          AND EXISTS (
              SELECT 1 FROM invoices inv
              WHERE inv.id = payments.invoice_id
                AND inv.customer_membership_id IS NOT NULL
          )
        """
    )
    op.execute(
        """
        UPDATE payments
        SET transaction_type = 'OVERTIME'
        WHERE invoice_id IS NOT NULL
          AND customer_membership_id IS NULL
          AND playing_session_id IS NULL
          AND booking_id IS NULL
          AND transaction_type = 'BOOKING_PAYMENT'
          AND EXISTS (
              SELECT 1 FROM invoices inv
              WHERE inv.id = payments.invoice_id
                AND inv.playing_session_id IS NOT NULL
          )
        """
    )
    op.create_check_constraint(
        "payment_transaction_type_valid",
        "payments",
        "transaction_type IN ('MEMBERSHIP_PURCHASE', 'MEMBERSHIP_RENEWAL', 'BOOKING_PAYMENT', 'SESSION_EXTRA_CHARGE', 'OVERTIME')",
    )


def downgrade() -> None:
    op.drop_constraint("payment_transaction_type_valid", "payments", type_="check")
    op.drop_index("ix_payments_transaction_type", table_name="payments")
    op.drop_column("payments", "transaction_type")
