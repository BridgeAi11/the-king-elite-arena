from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class BiometricDevice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered biometric terminal / local bridge scanner endpoint."""

    __tablename__ = "biometric_devices"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ONLINE', 'OFFLINE', 'DISCONNECTED', 'MAINTENANCE', 'INACTIVE')",
            name="biometric_device_status_valid",
        ),
    )

    device_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False, default="mock")
    bridge_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ONLINE")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    firmware_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class BiometricEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable log of biometric scans, device heartbeats, errors, and fallback check-ins."""

    __tablename__ = "biometric_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('ENROLL', 'VERIFY', 'CHECK_IN', 'CHECK_OUT', 'DEVICE_HEARTBEAT', 'DEVICE_ERROR', 'MANUAL_FALLBACK')",
            name="biometric_event_type_valid",
        ),
        CheckConstraint(
            "verification_result IN ('MATCHED', 'UNKNOWN_IDENTITY', 'DEVICE_OFFLINE', 'DUPLICATE_EVENT', 'REJECTED', 'ERROR', 'SUCCESS')",
            name="biometric_verification_result_valid",
        ),
    )

    external_event_id: Mapped[Optional[str]] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    device_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("biometric_devices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    device_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    biometric_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("biometrics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    playing_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playing_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    verification_result: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False, default="mock")
    template_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 4), nullable=True)
    processed_action: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    device: Mapped[Optional["BiometricDevice"]] = relationship("BiometricDevice")
