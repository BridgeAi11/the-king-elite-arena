from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limiter import SlidingWindowRateLimiter, get_client_ip
from app.schemas.website import (
    FacilityInfoRead,
    PublicEnquiryCreate,
    PublicEnquiryRead,
    PublicMembershipPlanRead,
    PublicPricingRead,
    PublicSiteSettingsRead,
    PublicSportRead,
)
from app.services.website_service import WebsiteService

router = APIRouter(prefix="/public", tags=["Public Website API"])

enquiry_rate_limiter = SlidingWindowRateLimiter(max_attempts=5, window_seconds=300)


@router.get("/site-settings", response_model=PublicSiteSettingsRead)
def get_public_site_settings(db: Session = Depends(get_db)) -> PublicSiteSettingsRead:
    """Return approved public branding, hero, about, and contact settings."""
    return WebsiteService(db).get_public_site_settings()


@router.get("/sports", response_model=List[PublicSportRead])
def get_public_sports(db: Session = Depends(get_db)) -> List[PublicSportRead]:
    """Return active sports configured for public display."""
    return WebsiteService(db).list_public_sports()


@router.get("/facilities", response_model=List[FacilityInfoRead])
def get_public_facilities(db: Session = Depends(get_db)) -> List[FacilityInfoRead]:
    """Return public descriptive facility and court showcase records (no live occupancy)."""
    return WebsiteService(db).list_facilities(public_only=True)


@router.get("/membership-plans", response_model=List[PublicMembershipPlanRead])
def get_public_membership_plans(
    sport_id: Optional[uuid.UUID] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[PublicMembershipPlanRead]:
    """Return active public membership plans directly from PostgreSQL."""
    return WebsiteService(db).list_public_membership_plans(sport_id=sport_id)


@router.get("/membership-plans/{plan_id}", response_model=PublicMembershipPlanRead)
def get_public_membership_plan_detail(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> PublicMembershipPlanRead:
    """Return a single active public membership plan detail."""
    return WebsiteService(db).get_public_membership_plan(plan_id)


@router.get("/pricing", response_model=List[PublicPricingRead])
def get_public_pricing(
    sport_id: Optional[uuid.UUID] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[PublicPricingRead]:
    """Return public-facing pricing rules without internal admin waiver details."""
    return WebsiteService(db).list_public_pricing(sport_id=sport_id)


@router.post("/enquiries", response_model=PublicEnquiryRead, status_code=status.HTTP_201_CREATED)
def submit_public_enquiry(
    payload: PublicEnquiryCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> PublicEnquiryRead:
    """Store a rate-limited visitor enquiry from the public Contact page."""
    client_ip = get_client_ip(request)
    enquiry_rate_limiter.check(f"enquiry:{client_ip}")
    return WebsiteService(db).submit_enquiry(payload=payload, ip_address=client_ip)
