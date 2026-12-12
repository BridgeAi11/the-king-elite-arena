from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.membership import (
    MembershipPlanCreate,
    MembershipPlanRead,
    MembershipPlanUpdate,
)
from app.services.membership_service import MembershipService

router = APIRouter(prefix="/membership-plans", tags=["Membership Plans"])


@router.get("", response_model=List[MembershipPlanRead])
def list_membership_plans(
    sport_id: Optional[uuid.UUID] = Query(default=None),
    active_only: Optional[bool] = Query(default=None),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[MembershipPlanRead]:
    """List sport-specific membership plans (Admin & Staff)."""
    return MembershipService(db).list_plans(sport_id=sport_id, active_only=active_only)


@router.post("", response_model=MembershipPlanRead, status_code=status.HTTP_201_CREATED)
def create_membership_plan(
    payload: MembershipPlanCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> MembershipPlanRead:
    """Create a membership plan (Admin only)."""
    return MembershipService(db).create_plan(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{plan_id}", response_model=MembershipPlanRead)
def get_membership_plan(
    plan_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> MembershipPlanRead:
    """Get membership plan details."""
    return MembershipService(db).get_plan(plan_id)


@router.patch("/{plan_id}", response_model=MembershipPlanRead)
def update_membership_plan(
    plan_id: uuid.UUID,
    payload: MembershipPlanUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> MembershipPlanRead:
    """Update or activate/deactivate a membership plan without altering past purchases (Admin only)."""
    return MembershipService(db).update_plan(
        plan_id=plan_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
