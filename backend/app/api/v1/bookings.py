from datetime import date
from typing import List, Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.booking import (
    BookingCancelRequest,
    BookingCreate,
    BookingParticipantAdd,
    BookingRead,
    BookingUpdate,
)
from app.services.booking_service import BookingService

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.get("", response_model=List[BookingRead])
def list_bookings(
    search: Optional[str] = Query(default=None, max_length=120),
    sport_id: Optional[uuid.UUID] = Query(default=None),
    booking_type: Optional[str] = Query(default=None, pattern="^(INDIVIDUAL|GROUP)$"),
    booking_status: Optional[str] = Query(
        default=None,
        pattern="^(CONFIRMED|PARTIALLY_STARTED|IN_PROGRESS|COMPLETED|CANCELLED)$",
    ),
    payment_status: Optional[str] = Query(
        default=None,
        pattern="^(PENDING|PARTIALLY_PAID|PAID|REFUNDED|CANCELLED)$",
    ),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[BookingRead]:
    """List shared-facility individual and group bookings (Admin & Staff)."""
    return BookingService(db).list_bookings(
        search=search,
        sport_id=sport_id,
        booking_type=booking_type,
        booking_status=booking_status,
        payment_status=payment_status,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Create a shared-facility individual or group booking inside one atomic transaction."""
    return BookingService(db).create_booking(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{booking_id}", response_model=BookingRead)
def get_booking(
    booking_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Get booking details and all participant allowances."""
    return BookingService(db).get_booking(booking_id)


@router.patch("/{booking_id}", response_model=BookingRead)
def update_booking(
    booking_id: uuid.UUID,
    payload: BookingUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Modify booking metadata or pending participant durations."""
    return BookingService(db).update_booking(
        booking_id=booking_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{booking_id}/participants", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
def add_booking_participant(
    booking_id: uuid.UUID,
    payload: BookingParticipantAdd,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Add a participant with an independent playing-hour allowance to a booking."""
    return BookingService(db).add_participant(
        booking_id=booking_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.delete("/{booking_id}/participants/{participant_id}", response_model=BookingRead)
def remove_booking_participant(
    booking_id: uuid.UUID,
    participant_id: uuid.UUID,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Remove a pending participant from a booking before their session begins."""
    return BookingService(db).remove_participant(
        booking_id=booking_id,
        participant_id=participant_id,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{booking_id}/cancel", response_model=BookingRead)
def cancel_booking(
    booking_id: uuid.UUID,
    request: Request,
    payload: Optional[BookingCancelRequest] = Body(default=None),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BookingRead:
    """Cancel a booking when no participants are actively checked in."""
    return BookingService(db).cancel_booking(
        booking_id=booking_id,
        reason=payload.reason if payload else None,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
