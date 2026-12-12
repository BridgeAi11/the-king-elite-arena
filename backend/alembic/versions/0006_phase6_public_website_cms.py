"""Phase 6 public website settings, facility descriptions, enquiries, and public visibility fields.

Revision ID: 0006_phase6_website
Revises: 0005_phase5_bio_notif
Create Date: 2026-12-06 19:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006_phase6_website"
down_revision: Union[str, None] = "0005_phase5_bio_notif"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sports", sa.Column("image_url", sa.String(length=500), nullable=True))
    op.add_column(
        "sports",
        sa.Column("show_on_website", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "sports",
        sa.Column(
            "highlights",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    op.add_column(
        "pricing_rules",
        sa.Column("show_on_website", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column("pricing_rules", sa.Column("public_conditions", sa.Text(), nullable=True))

    op.add_column(
        "membership_plans",
        sa.Column(
            "benefits",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column("membership_plans", sa.Column("terms", sa.Text(), nullable=True))
    op.add_column(
        "membership_plans",
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "membership_plans",
        sa.Column("show_on_website", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    op.create_table(
        "site_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "website_title",
            sa.String(length=150),
            nullable=False,
            server_default="The King Elite Arena",
        ),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column(
            "hero_heading",
            sa.String(length=200),
            nullable=False,
            server_default="PLAY MORE. PLAY BETTER.",
        ),
        sa.Column("hero_subheading", sa.Text(), nullable=False),
        sa.Column(
            "hero_image_urls",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "about_title",
            sa.String(length=150),
            nullable=False,
            server_default="About The King Elite Arena",
        ),
        sa.Column("about_description", sa.Text(), nullable=True),
        sa.Column("mission", sa.Text(), nullable=True),
        sa.Column("vision", sa.Text(), nullable=True),
        sa.Column("about_image_url", sa.String(length=500), nullable=True),
        sa.Column(
            "facility_highlights",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "why_choose_us",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "business_name",
            sa.String(length=150),
            nullable=False,
            server_default="The King Elite Arena",
        ),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("google_maps_url", sa.String(length=500), nullable=True),
        sa.Column("operating_hours", sa.Text(), nullable=True),
        sa.Column(
            "social_links",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_site_settings"),
    )

    op.create_table(
        "facilities_info",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sport_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("sport_type", sa.String(length=80), nullable=False),
        sa.Column("court_count", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "amenities",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("equipment_info", sa.Text(), nullable=True),
        sa.Column("operating_hours", sa.String(length=255), nullable=True),
        sa.Column("location_note", sa.String(length=255), nullable=True),
        sa.Column("rules", sa.Text(), nullable=True),
        sa.Column(
            "image_urls",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_visible", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sport_id"], ["sports.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_facilities_info"),
    )
    op.create_index("ix_facilities_info_sport_id", "facilities_info", ["sport_id"])

    op.create_table(
        "public_enquiries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("mobile_number", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("sport_interest", sa.String(length=80), nullable=True),
        sa.Column("subject", sa.String(length=180), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="NEW"),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('NEW', 'REVIEWED', 'CLOSED')",
            name="ck_public_enquiries_public_enquiry_status_valid",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_public_enquiries"),
    )
    op.create_index("ix_public_enquiries_status", "public_enquiries", ["status"])


def downgrade() -> None:
    op.drop_index("ix_public_enquiries_status", table_name="public_enquiries")
    op.drop_table("public_enquiries")
    op.drop_index("ix_facilities_info_sport_id", table_name="facilities_info")
    op.drop_table("facilities_info")
    op.drop_table("site_settings")

    op.drop_column("membership_plans", "show_on_website")
    op.drop_column("membership_plans", "display_order")
    op.drop_column("membership_plans", "terms")
    op.drop_column("membership_plans", "benefits")

    op.drop_column("pricing_rules", "public_conditions")
    op.drop_column("pricing_rules", "show_on_website")

    op.drop_column("sports", "highlights")
    op.drop_column("sports", "show_on_website")
    op.drop_column("sports", "image_url")
