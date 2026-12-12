from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.website import (
    FacilityInfoCreate,
    FacilityInfoRead,
    FacilityInfoUpdate,
    PublicEnquiryRead,
    PublicEnquiryUpdate,
    PublicSiteSettingsRead,
    SiteSettingUpdate,
)
from app.services.website_service import WebsiteService

router = APIRouter(prefix="/website", tags=["Admin Website Content Management"])


@router.get("/settings", response_model=PublicSiteSettingsRead)
def get_admin_site_settings(
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> PublicSiteSettingsRead:
    """Retrieve website CMS configuration (Admin only)."""
    return WebsiteService(db).get_public_site_settings()


@router.put("/settings", response_model=PublicSiteSettingsRead)
def update_admin_site_settings(
    payload: SiteSettingUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> PublicSiteSettingsRead:
    """Update public website hero, about, highlights, and contact settings (Admin only)."""
    return WebsiteService(db).update_site_settings(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/facilities", response_model=List[FacilityInfoRead])
def list_admin_facilities(
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> List[FacilityInfoRead]:
    """List all public facility showcase records including hidden/inactive ones (Admin only)."""
    return WebsiteService(db).list_facilities(public_only=False)


@router.post("/facilities", response_model=FacilityInfoRead, status_code=status.HTTP_201_CREATED)
def create_admin_facility(
    payload: FacilityInfoCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> FacilityInfoRead:
    """Create a descriptive facility showcase record (Admin only)."""
    return WebsiteService(db).create_facility(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/facilities/{facility_id}", response_model=FacilityInfoRead)
def update_admin_facility(
    facility_id: uuid.UUID,
    payload: FacilityInfoUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> FacilityInfoRead:
    """Update a facility showcase record (Admin only)."""
    return WebsiteService(db).update_facility(
        facility_id=facility_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.delete("/facilities/{facility_id}")
def delete_admin_facility(
    facility_id: uuid.UUID,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> dict:
    """Delete a descriptive facility showcase record (Admin only)."""
    return WebsiteService(db).delete_facility(
        facility_id=facility_id,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/enquiries", response_model=List[PublicEnquiryRead])
def list_admin_enquiries(
    status_filter: Optional[str] = Query(
        default=None, alias="status", pattern="^(NEW|REVIEWED|CLOSED)$"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[PublicEnquiryRead]:
    """List public contact enquiries submitted on /contact (Admin & Staff)."""
    return WebsiteService(db).list_enquiries(
        status_filter=status_filter, limit=limit, offset=offset
    )


@router.patch("/enquiries/{enquiry_id}", response_model=PublicEnquiryRead)
def update_admin_enquiry(
    enquiry_id: uuid.UUID,
    payload: PublicEnquiryUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> PublicEnquiryRead:
    """Update enquiry follow-up status and internal notes."""
    return WebsiteService(db).update_enquiry(
        enquiry_id=enquiry_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
