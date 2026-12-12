from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class FacilityCapacitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    max_players: int
    allow_admin_override: bool


class PricingRuleCreate(BaseModel):
    sport_id: uuid.UUID
    rule_name: str = Field(..., min_length=2, max_length=120)
    hourly_rate: Decimal = Field(..., ge=0)
    billing_increment_minutes: int = Field(default=30, gt=0, le=240)
    minimum_charge: Decimal = Field(default=Decimal("0.00"), ge=0)
    overtime_rate_per_hour: Decimal = Field(default=Decimal("0.00"), ge=0)
    grace_period_minutes: int = Field(default=10, ge=0, le=120)
    overtime_billing_unit_minutes: int = Field(default=30, gt=0, le=240)
    fixed_penalty_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    allow_membership_overtime_deduction: bool = True
    allow_staff_extension: bool = True
    is_active: bool = True
    show_on_website: bool = True
    public_conditions: Optional[str] = Field(default=None, max_length=2000)


class PricingRuleUpdate(BaseModel):
    rule_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    hourly_rate: Optional[Decimal] = Field(default=None, ge=0)
    billing_increment_minutes: Optional[int] = Field(default=None, gt=0, le=240)
    minimum_charge: Optional[Decimal] = Field(default=None, ge=0)
    overtime_rate_per_hour: Optional[Decimal] = Field(default=None, ge=0)
    grace_period_minutes: Optional[int] = Field(default=None, ge=0, le=120)
    overtime_billing_unit_minutes: Optional[int] = Field(default=None, gt=0, le=240)
    fixed_penalty_amount: Optional[Decimal] = Field(default=None, ge=0)
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    allow_membership_overtime_deduction: Optional[bool] = None
    allow_staff_extension: Optional[bool] = None
    is_active: Optional[bool] = None
    show_on_website: Optional[bool] = None
    public_conditions: Optional[str] = Field(default=None, max_length=2000)


class PricingRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sport_id: uuid.UUID
    sport_name: Optional[str] = None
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
    allow_membership_overtime_deduction: bool
    allow_staff_extension: bool
    allow_manual_waiver_roles: List[str]
    is_active: bool
    show_on_website: bool = True
    public_conditions: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SportCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=1000)
    hourly_rate: Decimal = Field(..., ge=0)
    overtime_rate_per_hour: Decimal = Field(default=Decimal("0.00"), ge=0)
    min_billable_minutes: int = Field(default=60, gt=0, le=600)
    billing_increment_minutes: int = Field(default=30, gt=0, le=240)
    membership_eligible: bool = True
    is_active: bool = True
    max_players: int = Field(default=16, gt=0, le=500)
    image_url: Optional[str] = Field(default=None, max_length=500)
    show_on_website: bool = True
    highlights: List[str] = Field(default_factory=list)


class SportUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=1000)
    hourly_rate: Optional[Decimal] = Field(default=None, ge=0)
    overtime_rate_per_hour: Optional[Decimal] = Field(default=None, ge=0)
    min_billable_minutes: Optional[int] = Field(default=None, gt=0, le=600)
    billing_increment_minutes: Optional[int] = Field(default=None, gt=0, le=240)
    membership_eligible: Optional[bool] = None
    is_active: Optional[bool] = None
    max_players: Optional[int] = Field(default=None, gt=0, le=500)
    image_url: Optional[str] = Field(default=None, max_length=500)
    show_on_website: Optional[bool] = None
    highlights: Optional[List[str]] = None


class SportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    hourly_rate: Decimal
    overtime_rate_per_hour: Decimal
    min_billable_minutes: int
    billing_increment_minutes: int
    membership_eligible: bool
    is_active: bool
    image_url: Optional[str] = None
    show_on_website: bool = True
    highlights: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    capacity: Optional[FacilityCapacitySummary] = None
    active_pricing_rule: Optional[PricingRuleRead] = None
