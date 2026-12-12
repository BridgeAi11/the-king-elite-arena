"""Phase 3 schema enhancements for independent playing sessions, attendance events, and atomic capacity.

Revision ID: 0003_phase3_sessions
Revises: 0002_phase2_enhancements
Create Date: 2026-11-29 22:02:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_sessions"
down_revision: Union[str, None] = "0002_phase2_enhancements"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. session_sequences for atomic session code generation
    op.create_table(
        "session_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="pk_session_sequences"),
    )

    # 2. facility_capacity: atomic occupancy + re-entry/expiry policy
    op.add_column(
        "facility_capacity",
        sa.Column("current_occupancy", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "facility_capacity",
        sa.Column("reentry_window_minutes", sa.Integer(), nullable=False, server_default="120"),
    )
    op.add_column(
        "facility_capacity",
        sa.Column("session_expiry_hours", sa.Integer(), nullable=False, server_default="12"),
    )
    op.create_check_constraint(
        op.f("ck_facility_capacity_current_occupancy_non_negative"),
        "facility_capacity",
        "current_occupancy >= 0",
    )
    op.create_check_constraint(
        op.f("ck_facility_capacity_reentry_window_non_negative"),
        "facility_capacity",
        "reentry_window_minutes >= 0",
    )
    op.create_check_constraint(
        op.f("ck_facility_capacity_session_expiry_hours_positive"),
        "facility_capacity",
        "session_expiry_hours > 0",
    )

    # 3. playing_sessions: booking_id, last_resumed_at, accumulated_active_seconds, expanded statuses
    op.add_column(
        "playing_sessions",
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "playing_sessions",
        sa.Column("last_resumed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "playing_sessions",
        sa.Column("accumulated_active_seconds", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_foreign_key(
        op.f("fk_playing_sessions_booking_id_bookings"),
        "playing_sessions",
        "bookings",
        ["booking_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_playing_sessions_booking_id", "playing_sessions", ["booking_id"], unique=False)
    op.create_check_constraint(
        op.f("ck_playing_sessions_session_accumulated_seconds_non_negative"),
        "playing_sessions",
        "accumulated_active_seconds >= 0",
    )
    op.create_check_constraint(
        op.f("ck_playing_sessions_session_checkout_after_checkin"),
        "playing_sessions",
        "check_out_at IS NULL OR check_out_at >= check_in_at",
    )

    # Replace session_status constraint & active session partial unique index
    op.drop_constraint("ck_playing_sessions_session_status_valid", "playing_sessions", type_="check")
    op.create_check_constraint(
        op.f("ck_playing_sessions_session_status_valid"),
        "playing_sessions",
        "session_status IN ('NOT_STARTED', 'ACTIVE', 'PAUSED', 'COMPLETED', 'OVERTIME', 'CANCELLED')",
    )
    op.drop_index("uq_active_session_per_customer", table_name="playing_sessions")
    op.create_index(
        "uq_active_session_per_customer",
        "playing_sessions",
        ["customer_id"],
        unique=True,
        postgresql_where=sa.text("session_status IN ('ACTIVE', 'PAUSED', 'OVERTIME')"),
    )

    # 4. attendance_events: reason + ADMIN_OVERRIDE event type + timestamps index
    op.add_column("attendance_events", sa.Column("reason", sa.Text(), nullable=True))
    op.create_index("ix_attendance_events_event_type", "attendance_events", ["event_type"], unique=False)
    op.create_index("ix_attendance_events_event_timestamp", "attendance_events", ["event_timestamp"], unique=False)
    op.drop_constraint("ck_attendance_events_attendance_event_type_valid", "attendance_events", type_="check")
    op.create_check_constraint(
        op.f("ck_attendance_events_attendance_event_type_valid"),
        "attendance_events",
        "event_type IN ('CHECK_IN', 'CHECK_OUT', 'PAUSE', 'RESUME', 'BIOMETRIC_REGISTER', 'BIOMETRIC_VERIFY_SUCCESS', 'BIOMETRIC_VERIFY_FAIL', 'MANUAL_CORRECTION', 'ADMIN_OVERRIDE')",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_attendance_events_attendance_event_type_valid"), "attendance_events", type_="check")
    op.create_check_constraint(
        "ck_attendance_events_attendance_event_type_valid",
        "attendance_events",
        "event_type IN ('CHECK_IN', 'CHECK_OUT', 'PAUSE', 'RESUME', 'BIOMETRIC_REGISTER', 'BIOMETRIC_VERIFY_SUCCESS', 'BIOMETRIC_VERIFY_FAIL', 'MANUAL_CORRECTION')",
    )
    op.drop_index("ix_attendance_events_event_timestamp", table_name="attendance_events")
    op.drop_index("ix_attendance_events_event_type", table_name="attendance_events")
    op.drop_column("attendance_events", "reason")

    op.drop_index("uq_active_session_per_customer", table_name="playing_sessions")
    op.create_index(
        "uq_active_session_per_customer",
        "playing_sessions",
        ["customer_id"],
        unique=True,
        postgresql_where=sa.text("session_status IN ('ACTIVE', 'PAUSED')"),
    )
    op.drop_constraint(op.f("ck_playing_sessions_session_status_valid"), "playing_sessions", type_="check")
    op.create_check_constraint(
        "ck_playing_sessions_session_status_valid",
        "playing_sessions",
        "session_status IN ('ACTIVE', 'PAUSED', 'COMPLETED', 'CANCELLED')",
    )
    op.drop_constraint(op.f("ck_playing_sessions_session_checkout_after_checkin"), "playing_sessions", type_="check")
    op.drop_constraint(op.f("ck_playing_sessions_session_accumulated_seconds_non_negative"), "playing_sessions", type_="check")
    op.drop_index("ix_playing_sessions_booking_id", table_name="playing_sessions")
    op.drop_constraint(op.f("fk_playing_sessions_booking_id_bookings"), "playing_sessions", type_="foreignkey")
    op.drop_column("playing_sessions", "accumulated_active_seconds")
    op.drop_column("playing_sessions", "last_resumed_at")
    op.drop_column("playing_sessions", "booking_id")

    op.drop_constraint(op.f("ck_facility_capacity_session_expiry_hours_positive"), "facility_capacity", type_="check")
    op.drop_constraint(op.f("ck_facility_capacity_reentry_window_non_negative"), "facility_capacity", type_="check")
    op.drop_constraint(op.f("ck_facility_capacity_current_occupancy_non_negative"), "facility_capacity", type_="check")
    op.drop_column("facility_capacity", "session_expiry_hours")
    op.drop_column("facility_capacity", "reentry_window_minutes")
    op.drop_column("facility_capacity", "current_occupancy")

    op.drop_table("session_sequences")
