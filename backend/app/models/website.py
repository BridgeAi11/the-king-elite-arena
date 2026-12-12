from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class SiteSetting(UUIDPrimaryKeyMixin, Base):
    """Admin-managed public website branding, hero, about, and contact configuration."""

    __tablename__ = "site_settings"

    website_title: Mapped[str] = mapped_column(
        String(150), nullable=False, default="The King Elite Arena"
    )
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    hero_heading: Mapped[str] = mapped_column(
        String(200), nullable=False, default="PLAY MORE. PLAY BETTER."
    )
    hero_subheading: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Experience Badminton and Pickleball at The King Elite Arena.",
    )
    hero_image_urls: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)

    about_title: Mapped[str] = mapped_column(
        String(150), nullable=False, default="About The King Elite Arena"
    )
    about_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mission: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vision: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    about_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    facility_highlights: Mapped[List[Dict[str, str]]] = mapped_column(
        JSONType, nullable=False, default=list
    )
    why_choose_us: Mapped[List[Dict[str, str]]] = mapped_column(
        JSONType, nullable=False, default=list
    )

    business_name: Mapped[str] = mapped_column(
        String(150), nullable=False, default="The King Elite Arena"
    )
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    google_maps_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    operating_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    social_links: Mapped[Dict[str, str]] = mapped_column(JSONType, nullable=False, default=dict)

    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class FacilityInfo(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Descriptive public showcase for club sports infrastructure (separate from court booking/capacity)."""

    __tablename__ = "facilities_info"

    sport_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    sport_type: Mapped[str] = mapped_column(String(80), nullable=False)
    court_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    amenities: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)
    equipment_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    operating_hours: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    rules: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_urls: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    sport = relationship("Sport", foreign_keys=[sport_id])


class PublicEnquiry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public visitor contact enquiry submitted from /contact page."""

    __tablename__ = "public_enquiries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('NEW', 'REVIEWED', 'CLOSED')",
            name="public_enquiry_status_valid",
        ),
    )

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sport_interest: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    subject: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="NEW", index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
