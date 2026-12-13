from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class HighlightItem(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field(..., min_length=1, max_length=500)


class PublicSiteSettingsRead(BaseModel):
    website_title: str
    logo_url: Optional[str] = None
    hero_heading: str
    hero_subheading: str
    hero_image_urls: List[str] = Field(default_factory=list)
    about_title: str
    about_description: Optional[str] = None
    mission: Optional[str] = None
    vision: Optional[str] = None
    about_image_url: Optional[str] = None
    facility_highlights: List[HighlightItem] = Field(default_factory=list)
    why_choose_us: List[HighlightItem] = Field(default_factory=list)
    business_name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    google_maps_url: Optional[str] = None
    operating_hours: Optional[str] = None
    social_links: Dict[str, str] = Field(default_factory=dict)
    updated_at: datetime


class SiteSettingUpdate(BaseModel):
    website_title: Optional[str] = Field(default=None, min_length=2, max_length=150)
    logo_url: Optional[str] = Field(default=None, max_length=500)
    hero_heading: Optional[str] = Field(default=None, min_length=2, max_length=200)
    hero_subheading: Optional[str] = Field(default=None, max_length=1000)
    hero_image_urls: Optional[List[str]] = None
    about_title: Optional[str] = Field(default=None, max_length=150)
    about_description: Optional[str] = Field(default=None, max_length=3000)
    mission: Optional[str] = Field(default=None, max_length=1500)
    vision: Optional[str] = Field(default=None, max_length=1500)
    about_image_url: Optional[str] = Field(default=None, max_length=500)
    facility_highlights: Optional[List[HighlightItem]] = None
    why_choose_us: Optional[List[HighlightItem]] = None
    business_name: Optional[str] = Field(default=None, max_length=150)
    address: Optional[str] = Field(default=None, max_length=1000)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=255)
    google_maps_url: Optional[str] = Field(default=None, max_length=500)
    operating_hours: Optional[str] = Field(default=None, max_length=1000)
    social_links: Optional[Dict[str, str]] = None


class PublicSportRead(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    image_url: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)
    hourly_rate: Decimal
    overtime_rate_per_hour: Decimal
    min_billable_minutes: int
    billing_increment_minutes: int
    membership_eligible: bool
    is_active: bool
    max_players: Optional[int] = None


class PublicPricingRead(BaseModel):
    id: uuid.UUID
    sport_id: uuid.UUID
    sport_name: str
    sport_slug: str
    rule_name: str
    hourly_rate: Decimal
    billing_increment_minutes: int
    minimum_charge: Decimal
    overtime_rate_per_hour: Decimal
    grace_period_minutes: int
    overtime_billing_unit_minutes: int
    fixed_penalty_amount: Decimal
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    public_conditions: Optional[str] = None


class PublicMembershipPlanRead(BaseModel):
    id: uuid.UUID
    name: str
    sport_id: uuid.UUID
    sport_name: str
    sport_slug: str
    price: Decimal
    validity_days: int
    included_minutes: int
    included_hours: Decimal
    grace_minutes: int = 0
    grace_hours: Decimal = Decimal("0.00")
    total_available_minutes: int = 0
    total_available_hours: Decimal = Decimal("0.00")
    additional_hour_rate: Decimal
    description: Optional[str] = None
    benefits: List[str] = Field(default_factory=list)
    terms: Optional[str] = None
    display_order: int
    is_active: bool


class FacilityInfoCreate(BaseModel):
    sport_id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=2, max_length=150)
    sport_type: str = Field(..., min_length=2, max_length=80)
    court_count: Optional[int] = Field(default=None, ge=1, le=200)
    description: Optional[str] = Field(default=None, max_length=2500)
    amenities: List[str] = Field(default_factory=list)
    equipment_info: Optional[str] = Field(default=None, max_length=1500)
    operating_hours: Optional[str] = Field(default=None, max_length=255)
    location_note: Optional[str] = Field(default=None, max_length=255)
    rules: Optional[str] = Field(default=None, max_length=2000)
    image_urls: List[str] = Field(default_factory=list)
    display_order: int = 0
    is_visible: bool = True
    is_active: bool = True


class FacilityInfoUpdate(BaseModel):
    sport_id: Optional[uuid.UUID] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    sport_type: Optional[str] = Field(default=None, min_length=2, max_length=80)
    court_count: Optional[int] = Field(default=None, ge=1, le=200)
    description: Optional[str] = Field(default=None, max_length=2500)
    amenities: Optional[List[str]] = None
    equipment_info: Optional[str] = Field(default=None, max_length=1500)
    operating_hours: Optional[str] = Field(default=None, max_length=255)
    location_note: Optional[str] = Field(default=None, max_length=255)
    rules: Optional[str] = Field(default=None, max_length=2000)
    image_urls: Optional[List[str]] = None
    display_order: Optional[int] = None
    is_visible: Optional[bool] = None
    is_active: Optional[bool] = None


class FacilityInfoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sport_id: Optional[uuid.UUID] = None
    name: str
    sport_type: str
    court_count: Optional[int] = None
    description: Optional[str] = None
    amenities: List[str] = Field(default_factory=list)
    equipment_info: Optional[str] = None
    operating_hours: Optional[str] = None
    location_note: Optional[str] = None
    rules: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)
    display_order: int
    is_visible: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PublicEnquiryCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    mobile_number: str = Field(..., min_length=7, max_length=30)
    email: Optional[EmailStr] = None
    sport_interest: Optional[str] = Field(default=None, max_length=80)
    subject: str = Field(..., min_length=2, max_length=180)
    message: str = Field(..., min_length=5, max_length=3000)


class PublicEnquiryUpdate(BaseModel):
    status: Optional[Literal["NEW", "REVIEWED", "CLOSED"]] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class PublicEnquiryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    mobile_number: str
    email: Optional[str] = None
    sport_interest: Optional[str] = None
    subject: str
    message: str
    status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
