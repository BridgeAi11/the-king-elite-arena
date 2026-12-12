"""Add persistent one-time user bootstrap lock table.

Revision ID: 0011_user_bootstrap_state
Revises: 0010_cust_opt_aadhaar
Create Date: 2026-12-12 15:15:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_user_bootstrap_state"
down_revision: Union[str, None] = "0010_cust_opt_aadhaar"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "system_bootstrap_state",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("bootstrap_key", sa.String(length=64), nullable=False),
        sa.Column("completed_by_ip", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("bootstrap_key", name="uq_system_bootstrap_state_key"),
    )
    op.create_index(
        "ix_system_bootstrap_state_bootstrap_key",
        "system_bootstrap_state",
        ["bootstrap_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_system_bootstrap_state_bootstrap_key", table_name="system_bootstrap_state")
    op.drop_table("system_bootstrap_state")
