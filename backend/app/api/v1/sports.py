from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.facility import SportCreate, SportRead, SportUpdate
from app.services.facility_service import FacilityPricingService

router = APIRouter(prefix="/sports", tags=["Sports Management"])


@router.get("", response_model=List[SportRead])
def list_sports(
    active_only: Optional[bool] = Query(default=None),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[SportRead]:
    """List configured facility sports and their active pricing/capacity."""
    return FacilityPricingService(db).list_sports(active_only=active_only)


@router.post("", response_model=SportRead, status_code=status.HTTP_201_CREATED)
def create_sport(
    payload: SportCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> SportRead:
    """Create a new sport with default capacity and pricing rule (Admin only)."""
    return FacilityPricingService(db).create_sport(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/{sport_id}", response_model=SportRead)
def update_sport(
    sport_id: uuid.UUID,
    payload: SportUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> SportRead:
    """Update sport details, billing settings, or active status (Admin only)."""
    return FacilityPricingService(db).update_sport(
        sport_id=sport_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
