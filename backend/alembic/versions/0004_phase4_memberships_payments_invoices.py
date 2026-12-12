"""Phase 4 schema enhancements for memberships, counter payments, and billing invoices.

Revision ID: 0004_phase4_billing
Revises: 0003_phase3_sessions
Create Date: 2026-11-30 15:12:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase4_billing"
down_revision: Union[str, None] = "0003_phase3_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Atomic sequence tables
    op.create_table(
        "payment_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="pk_payment_sequences"),
    )
    op.create_table(
        "invoice_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="pk_invoice_sequences"),
    )

    # 2. customer_memberships: snapshots, purchase_date, payment_status, PENDING_PAYMENT status
    op.add_column(
        "customer_memberships",
        sa.Column("plan_name_snapshot", sa.String(length=120), nullable=False, server_default=""),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("plan_price_snapshot", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
    )
    op.add_column(
        "customer_memberships",
        sa.Column(
            "purchase_date",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("payment_status", sa.String(length=24), nullable=False, server_default="PAID"),
    )
    op.add_column(
        "customer_memberships",
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_customer_memberships_membership_price_snapshot_non_negative"),
        "customer_memberships",
        "plan_price_snapshot >= 0",
    )
    op.create_check_constraint(
        op.f("ck_customer_memberships_membership_payment_status_valid"),
        "customer_memberships",
        "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'FAILED', 'REFUNDED', 'CANCELLED')",
    )
    op.drop_constraint(
        "ck_customer_memberships_membership_status_valid",
        "customer_memberships",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_customer_memberships_membership_status_valid"),
        "customer_memberships",
        "status IN ('ACTIVE', 'EXPIRED', 'EXHAUSTED', 'CANCELLED', 'PENDING_PAYMENT')",
    )
    op.create_index("ix_customer_memberships_status", "customer_memberships", ["status"], unique=False)

    # 3. membership_transactions: prevent duplicate session deduction
    op.create_index(
        "uq_membership_tx_session_deduct",
        "membership_transactions",
        ["customer_membership_id", "playing_session_id", "transaction_type"],
        unique=True,
        postgresql_where=sa.text(
            "playing_session_id IS NOT NULL AND transaction_type = 'DEDUCT_SESSION'"
        ),
    )

    # 4. invoices & invoice_items
    op.create_table(
        "invoices",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_number", sa.String(length=40), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sport_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("customer_mobile_snapshot", sa.String(length=20), nullable=False),
        sa.Column("sport_name_snapshot", sa.String(length=80), nullable=True),
        sa.Column("subtotal_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("invoice_status", sa.String(length=24), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("subtotal_amount >= 0", name=op.f("ck_invoices_invoice_subtotal_non_negative")),
        sa.CheckConstraint("discount_amount >= 0", name=op.f("ck_invoices_invoice_discount_non_negative")),
        sa.CheckConstraint("total_amount >= 0", name=op.f("ck_invoices_invoice_total_non_negative")),
        sa.CheckConstraint("paid_amount >= 0", name=op.f("ck_invoices_invoice_paid_non_negative")),
        sa.CheckConstraint("balance_due >= 0", name=op.f("ck_invoices_invoice_balance_non_negative")),
        sa.CheckConstraint(
            "invoice_status IN ('DRAFT', 'ISSUED', 'PARTIALLY_PAID', 'PAID', 'VOID')",
            name=op.f("ck_invoices_invoice_status_valid"),
        ),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], name="fk_invoices_booking_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name="fk_invoices_customer_id", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_membership_id"], ["customer_memberships.id"], name="fk_invoices_membership_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["issued_by"], ["users.id"], name="fk_invoices_issued_by", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], name="fk_invoices_session_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], name="fk_invoices_sport_id", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_invoices"),
        sa.UniqueConstraint("invoice_number", name="uq_invoices_invoice_number"),
    )
    op.create_index("ix_invoices_booking_id", "invoices", ["booking_id"], unique=False)
    op.create_index("ix_invoices_customer_id", "invoices", ["customer_id"], unique=False)
    op.create_index("ix_invoices_customer_membership_id", "invoices", ["customer_membership_id"], unique=False)
    op.create_index("ix_invoices_invoice_number", "invoices", ["invoice_number"], unique=True)
    op.create_index("ix_invoices_invoice_status", "invoices", ["invoice_status"], unique=False)
    op.create_index("ix_invoices_playing_session_id", "invoices", ["playing_session_id"], unique=False)

    op.create_table(
        "invoice_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "item_type IN ('BOOKING', 'MEMBERSHIP', 'SESSION_USAGE', 'OVERTIME', 'PENALTY', 'ADDITIONAL_FEE')",
            name=op.f("ck_invoice_items_invoice_item_type_valid"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_invoice_items_invoice_item_qty_positive")),
        sa.CheckConstraint("unit_price >= 0", name=op.f("ck_invoice_items_invoice_item_unit_price_non_negative")),
        sa.CheckConstraint("line_total >= 0", name=op.f("ck_invoice_items_invoice_item_line_total_non_negative")),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_invoice_items_invoice_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_invoice_items"),
    )
    op.create_index("ix_invoice_items_invoice_id", "invoice_items", ["invoice_id"], unique=False)

    # 5. payments: session_id, invoice_id, idempotency_key, FAILED status
    op.add_column("payments", sa.Column("idempotency_key", sa.String(length=80), nullable=True))
    op.add_column("payments", sa.Column("playing_session_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("payments", sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_unique_constraint("uq_payments_idempotency_key", "payments", ["idempotency_key"])
    op.create_foreign_key(
        "fk_payments_session_id",
        "payments",
        "playing_sessions",
        ["playing_session_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_payments_invoice_id",
        "payments",
        "invoices",
        ["invoice_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_payments_playing_session_id", "payments", ["playing_session_id"], unique=False)
    op.create_index("ix_payments_invoice_id", "payments", ["invoice_id"], unique=False)
    op.create_index("ix_payments_payment_status", "payments", ["payment_status"], unique=False)
    op.drop_constraint("ck_payments_payment_status_valid", "payments", type_="check")
    op.create_check_constraint(
        op.f("ck_payments_payment_status_valid"),
        "payments",
        "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'FAILED', 'REFUNDED', 'CANCELLED')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_payments_payment_status_valid"), "payments", type_="check")
    op.create_check_constraint(
        "ck_payments_payment_status_valid",
        "payments",
        "payment_status IN ('PENDING', 'PARTIALLY_PAID', 'PAID', 'REFUNDED', 'CANCELLED')",
    )
    op.drop_index("ix_payments_payment_status", table_name="payments")
    op.drop_index("ix_payments_invoice_id", table_name="payments")
    op.drop_index("ix_payments_playing_session_id", table_name="payments")
    op.drop_constraint("fk_payments_invoice_id", "payments", type_="foreignkey")
    op.drop_constraint("fk_payments_session_id", "payments", type_="foreignkey")
    op.drop_constraint("uq_payments_idempotency_key", "payments", type_="unique")
    op.drop_column("payments", "invoice_id")
    op.drop_column("payments", "playing_session_id")
    op.drop_column("payments", "idempotency_key")

    op.drop_table("invoice_items")
    op.drop_table("invoices")

    op.drop_index("uq_membership_tx_session_deduct", table_name="membership_transactions")
    op.drop_index("ix_customer_memberships_status", table_name="customer_memberships")
    op.drop_constraint(op.f("ck_customer_memberships_membership_status_valid"), "customer_memberships", type_="check")
    op.create_check_constraint(
        "ck_customer_memberships_membership_status_valid",
        "customer_memberships",
        "status IN ('ACTIVE', 'EXPIRED', 'EXHAUSTED', 'CANCELLED')",
    )
    op.drop_constraint(op.f("ck_customer_memberships_membership_payment_status_valid"), "customer_memberships", type_="check")
    op.drop_constraint(op.f("ck_customer_memberships_membership_price_snapshot_non_negative"), "customer_memberships", type_="check")
    op.drop_column("customer_memberships", "notes")
    op.drop_column("customer_memberships", "payment_status")
    op.drop_column("customer_memberships", "purchase_date")
    op.drop_column("customer_memberships", "plan_price_snapshot")
    op.drop_column("customer_memberships", "plan_name_snapshot")

    op.drop_table("invoice_sequences")
    op.drop_table("payment_sequences")
