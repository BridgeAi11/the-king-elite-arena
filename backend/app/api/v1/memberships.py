from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.membership import (
    CustomerMembershipRead,
    MembershipAssignRequest,
    MembershipCancelRequest,
)
from app.services.membership_service import MembershipService

router = APIRouter(prefix="/memberships", tags=["Customer Memberships"])


@router.get("", response_model=List[CustomerMembershipRead])
def list_memberships(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    sport_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        pattern="^(ACTIVE|EXPIRED|EXHAUSTED|CANCELLED|PENDING_PAYMENT)$",
    ),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[CustomerMembershipRead]:
    """List individual customer memberships with sport, status, and search filters."""
    return MembershipService(db).list_memberships(
        customer_id=customer_id,
        sport_id=sport_id,
        status_filter=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=CustomerMembershipRead, status_code=status.HTTP_201_CREATED)
def assign_membership(
    payload: MembershipAssignRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerMembershipRead:
    """Assign a membership plan to an individual customer."""
    return MembershipService(db).assign_membership(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{membership_id}", response_model=CustomerMembershipRead)
def get_membership(
    membership_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerMembershipRead:
    """Get membership details including immutable minute transaction ledger."""
    return MembershipService(db).get_membership(membership_id)


@router.post("/{membership_id}/cancel", response_model=CustomerMembershipRead)
def cancel_membership(
    membership_id: uuid.UUID,
    payload: MembershipCancelRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerMembershipRead:
    """Cancel an active or pending customer membership."""
    return MembershipService(db).cancel_membership(
        membership_id=membership_id,
        reason=payload.reason,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
