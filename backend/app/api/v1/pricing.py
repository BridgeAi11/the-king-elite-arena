from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.facility import PricingRuleCreate, PricingRuleRead, PricingRuleUpdate
from app.services.facility_service import FacilityPricingService

router = APIRouter(prefix="/pricing", tags=["Pricing Rules"])


@router.get("", response_model=List[PricingRuleRead])
def list_pricing_rules(
    sport_id: Optional[uuid.UUID] = Query(default=None),
    active_only: Optional[bool] = Query(default=None),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[PricingRuleRead]:
    """List sport pricing rules (Admin & Staff read access)."""
    return FacilityPricingService(db).list_pricing_rules(
        sport_id=sport_id,
        active_only=active_only,
    )


@router.post("", response_model=PricingRuleRead, status_code=status.HTTP_201_CREATED)
def create_pricing_rule(
    payload: PricingRuleCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> PricingRuleRead:
    """Create a sport pricing rule (Admin only)."""
    return FacilityPricingService(db).create_pricing_rule(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/{rule_id}", response_model=PricingRuleRead)
def update_pricing_rule(
    rule_id: uuid.UUID,
    payload: PricingRuleUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> PricingRuleRead:
    """Update a sport pricing rule (Admin only)."""
    return FacilityPricingService(db).update_pricing_rule(
        rule_id=rule_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
