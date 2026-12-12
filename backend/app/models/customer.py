from datetime import datetime
from typing import List, Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import mask_aadhaar_last4
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Facility customer profile (supports individual and group bookings)."""

    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(
            "biometric_status IN ('NOT_REGISTERED', 'ACTIVE', 'CONSENT_NON_BIOMETRIC', 'REVOKED')",
            name="biometric_status_valid",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')",
            name="customer_status_valid",
        ),
        CheckConstraint(
            "aadhaar_last4 IS NULL OR length(aadhaar_last4) = 4",
            name="customer_aadhaar_last4_valid",
        ),
    )

    customer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    registration_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    biometric_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="NOT_REGISTERED",
    )
    non_biometric_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aadhaar_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aadhaar_last4: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)
    aadhaar_consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    aadhaar_consent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    aadhaar_purpose: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    merged_into_customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    biometrics: Mapped[List["Biometric"]] = relationship("Biometric", back_populates="customer")

    @property
    def has_aadhaar(self) -> bool:
        return bool(self.aadhaar_last4 and self.aadhaar_encrypted)

    @property
    def aadhaar_masked(self) -> Optional[str]:
        return mask_aadhaar_last4(self.aadhaar_last4)


class Biometric(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Secure biometric template reference or non-biometric consent record. Never stores raw images."""

    __tablename__ = "biometrics"
    __table_args__ = (
        CheckConstraint(
            "consent_type IN ('BIOMETRIC', 'NON_BIOMETRIC_ALTERNATIVE')",
            name="consent_type_valid",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'REVOKED')",
            name="biometric_record_status_valid",
        ),
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    device_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    template_reference: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    template_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    finger_label: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    consent_type: Mapped[str] = mapped_column(String(32), nullable=False, default="BIOMETRIC")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    registered_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="biometrics")
