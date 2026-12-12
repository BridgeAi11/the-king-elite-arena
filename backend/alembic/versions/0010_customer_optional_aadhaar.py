"""Add encrypted optional Aadhaar columns to customers table.

Revision ID: 0010_cust_opt_aadhaar
Revises: 0009_payment_tx_type
Create Date: 2026-12-12 13:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_cust_opt_aadhaar"
down_revision: Union[str, None] = "0009_payment_tx_type"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("aadhaar_encrypted", sa.Text(), nullable=True))
    op.add_column("customers", sa.Column("aadhaar_last4", sa.String(length=4), nullable=True))
    op.add_column(
        "customers",
        sa.Column(
            "aadhaar_consent_given",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "customers",
        sa.Column("aadhaar_consent_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("customers", sa.Column("aadhaar_purpose", sa.String(length=255), nullable=True))
    op.create_check_constraint(
        "customer_aadhaar_last4_valid",
        "customers",
        "aadhaar_last4 IS NULL OR length(aadhaar_last4) = 4",
    )


def downgrade() -> None:
    op.drop_constraint("customer_aadhaar_last4_valid", "customers", type_="check")
    op.drop_column("customers", "aadhaar_purpose")
    op.drop_column("customers", "aadhaar_consent_at")
    op.drop_column("customers", "aadhaar_consent_given")
    op.drop_column("customers", "aadhaar_last4")
    op.drop_column("customers", "aadhaar_encrypted")
