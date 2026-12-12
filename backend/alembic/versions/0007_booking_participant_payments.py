"""Add booking participant payment allocation, admin exception flags, and payment->participant FK.

Revision ID: 0007_booking_part_pay
Revises: 0006_phase6_website
Create Date: 2026-12-12 08:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_booking_part_pay"
down_revision: Union[str, None] = "0006_phase6_website"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column(
            "admin_payment_exception",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column("bookings", sa.Column("admin_payment_exception_reason", sa.Text(), nullable=True))
    op.add_column(
        "bookings",
        sa.Column(
            "admin_payment_exception_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    op.add_column(
        "booking_participants",
        sa.Column(
            "paid_amount",
            sa.Numeric(10, 2),
            nullable=False,
            server_default=sa.text("0.00"),
        ),
    )
    op.add_column(
        "booking_participants",
        sa.Column(
            "payment_status",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'PENDING'"),
        ),
    )
    op.create_check_constraint(
        "participant_paid_amount_non_negative",
        "booking_participants",
        "paid_amount >= 0",
    )
    op.create_check_constraint(
        "participant_payment_status_valid",
        "booking_participants",
        "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
    )

    op.add_column(
        "payments",
        sa.Column(
            "booking_participant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("booking_participants.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_payments_booking_participant_id", "payments", ["booking_participant_id"])


def downgrade() -> None:
    op.drop_index("ix_payments_booking_participant_id", table_name="payments")
    op.drop_column("payments", "booking_participant_id")

    op.drop_constraint("participant_payment_status_valid", "booking_participants", type_="check")
    op.drop_constraint("participant_paid_amount_non_negative", "booking_participants", type_="check")
    op.drop_column("booking_participants", "payment_status")
    op.drop_column("booking_participants", "paid_amount")

    op.drop_column("bookings", "admin_payment_exception_by")
    op.drop_column("bookings", "admin_payment_exception_reason")
    op.drop_column("bookings", "admin_payment_exception")
