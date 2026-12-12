"""Phase 5 biometric devices, biometric events, notification templates, and notification settings.

Revision ID: 0005_phase5_bio_notif
Revises: 0004_phase4_billing
Create Date: 2026-11-30 17:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_phase5_bio_notif"
down_revision: Union[str, None] = "0004_phase4_billing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "biometric_devices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("device_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False, server_default="mock"),
        sa.Column("bridge_url", sa.String(length=255), nullable=True),
        sa.Column("location_label", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ONLINE"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("firmware_version", sa.String(length=64), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('ONLINE', 'OFFLINE', 'DISCONNECTED', 'MAINTENANCE', 'INACTIVE')",
            name="ck_biometric_devices_biometric_device_status_valid",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_biometric_devices"),
        sa.UniqueConstraint("device_code", name="uq_biometric_devices_device_code"),
    )
    op.create_index("ix_biometric_devices_device_code", "biometric_devices", ["device_code"])

    op.create_table(
        "biometric_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("external_event_id", sa.String(length=128), nullable=True),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("device_code", sa.String(length=64), nullable=True),
        sa.Column("biometric_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=True),
        sa.Column("playing_session_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("verification_result", sa.String(length=32), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False, server_default="mock"),
        sa.Column("template_reference", sa.String(length=255), nullable=True),
        sa.Column("confidence_score", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("processed_action", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_by", sa.Uuid(), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('ENROLL', 'VERIFY', 'CHECK_IN', 'CHECK_OUT', 'DEVICE_HEARTBEAT', 'DEVICE_ERROR', 'MANUAL_FALLBACK')",
            name="ck_biometric_events_biometric_event_type_valid",
        ),
        sa.CheckConstraint(
            "verification_result IN ('MATCHED', 'UNKNOWN_IDENTITY', 'DEVICE_OFFLINE', 'DUPLICATE_EVENT', 'REJECTED', 'ERROR', 'SUCCESS')",
            name="ck_biometric_events_biometric_verification_result_valid",
        ),
        sa.ForeignKeyConstraint(["biometric_id"], ["biometrics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["device_id"], ["biometric_devices.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["playing_session_id"], ["playing_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_biometric_events"),
        sa.UniqueConstraint("external_event_id", name="uq_biometric_events_external_event_id"),
    )
    op.create_index("ix_biometric_events_external_event_id", "biometric_events", ["external_event_id"])
    op.create_index("ix_biometric_events_device_id", "biometric_events", ["device_id"])
    op.create_index("ix_biometric_events_device_code", "biometric_events", ["device_code"])
    op.create_index("ix_biometric_events_biometric_id", "biometric_events", ["biometric_id"])
    op.create_index("ix_biometric_events_customer_id", "biometric_events", ["customer_id"])
    op.create_index("ix_biometric_events_playing_session_id", "biometric_events", ["playing_session_id"])
    op.create_index("ix_biometric_events_event_type", "biometric_events", ["event_type"])
    op.create_index("ix_biometric_events_verification_result", "biometric_events", ["verification_result"])
    op.create_index("ix_biometric_events_event_timestamp", "biometric_events", ["event_timestamp"])

    op.create_table(
        "notification_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("body_template", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "channel IN ('SMS', 'WHATSAPP')",
            name="ck_notification_templates_notification_tpl_channel_valid",
        ),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_notification_templates"),
        sa.UniqueConstraint(
            "event_type",
            "channel",
            name="uq_notification_template_event_channel",
        ),
    )
    op.create_index("ix_notification_templates_event_type", "notification_templates", ["event_type"])

    op.create_table(
        "notification_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sms_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("whatsapp_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sms_provider", sa.String(length=64), nullable=False, server_default="mock"),
        sa.Column("whatsapp_provider", sa.String(length=64), nullable=False, server_default="mock"),
        sa.Column("expiry_reminder_days", sa.Integer(), nullable=False, server_default="5"),
        sa.Column(
            "low_balance_threshold_minutes", sa.Integer(), nullable=False, server_default="120"
        ),
        sa.Column(
            "auto_send_booking_confirm", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "auto_send_booking_cancel", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "auto_send_membership_confirm",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "auto_send_payment_confirm", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("auto_send_invoice", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_notification_settings"),
    )

    op.add_column(
        "notifications",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
    )
    op.add_column("notifications", sa.Column("template_id", sa.Uuid(), nullable=True))
    op.add_column("notifications", sa.Column("customer_membership_id", sa.Uuid(), nullable=True))
    op.add_column("notifications", sa.Column("payment_id", sa.Uuid(), nullable=True))
    op.add_column("notifications", sa.Column("invoice_id", sa.Uuid(), nullable=True))
    op.add_column(
        "notifications",
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "notifications",
        sa.Column("last_retry_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column(
            "payload_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_index("ix_notifications_idempotency_key", "notifications", ["idempotency_key"], unique=True)
    op.create_index("ix_notifications_customer_membership_id", "notifications", ["customer_membership_id"])
    op.create_index("ix_notifications_payment_id", "notifications", ["payment_id"])
    op.create_index("ix_notifications_invoice_id", "notifications", ["invoice_id"])
    op.create_foreign_key(
        "fk_notifications_template_id",
        "notifications",
        "notification_templates",
        ["template_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_notifications_customer_membership_id",
        "notifications",
        "customer_memberships",
        ["customer_membership_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_notifications_payment_id",
        "notifications",
        "payments",
        ["payment_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_notifications_invoice_id",
        "notifications",
        "invoices",
        ["invoice_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_notifications_invoice_id", "notifications", type_="foreignkey")
    op.drop_constraint("fk_notifications_payment_id", "notifications", type_="foreignkey")
    op.drop_constraint("fk_notifications_customer_membership_id", "notifications", type_="foreignkey")
    op.drop_constraint("fk_notifications_template_id", "notifications", type_="foreignkey")
    op.drop_index("ix_notifications_invoice_id", table_name="notifications")
    op.drop_index("ix_notifications_payment_id", table_name="notifications")
    op.drop_index("ix_notifications_customer_membership_id", table_name="notifications")
    op.drop_index("ix_notifications_idempotency_key", table_name="notifications")
    op.drop_column("notifications", "payload_json")
    op.drop_column("notifications", "last_retry_at")
    op.drop_column("notifications", "retry_count")
    op.drop_column("notifications", "invoice_id")
    op.drop_column("notifications", "payment_id")
    op.drop_column("notifications", "customer_membership_id")
    op.drop_column("notifications", "template_id")
    op.drop_column("notifications", "idempotency_key")

    op.drop_table("notification_settings")
    op.drop_index("ix_notification_templates_event_type", table_name="notification_templates")
    op.drop_table("notification_templates")
    op.drop_table("biometric_events")
    op.drop_table("biometric_devices")
