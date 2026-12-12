from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.session import (
    CapacityOverrideRequest,
    FacilityCapacityUpdate,
    FacilityOccupancyDashboardRead,
    SessionRead,
    SportOccupancyRead,
)
from app.services.session_service import SessionService

router = APIRouter(prefix="/facility", tags=["Shared Facility Capacity"])


@router.get("/occupancy", response_model=FacilityOccupancyDashboardRead)
def get_facility_occupancy(
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> FacilityOccupancyDashboardRead:
    """Get live sport-level facility occupancy, active/paused/overtime counts, and recent movements."""
    return SessionService(db).get_occupancy_dashboard()


@router.get("/capacity", response_model=List[SportOccupancyRead])
def list_facility_capacities(
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[SportOccupancyRead]:
    """List sport-level shared facility capacity configurations."""
    return SessionService(db).list_capacities()


@router.patch("/capacity/{sport_id}", response_model=SportOccupancyRead)
def update_facility_capacity(
    sport_id: uuid.UUID,
    payload: FacilityCapacityUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> SportOccupancyRead:
    """Configure maximum players, override flag, and re-entry/expiry policy per sport (Admin only)."""
    return SessionService(db).update_capacity(
        sport_id=sport_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/capacity/override", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
def admin_capacity_override(
    payload: CapacityOverrideRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Admit a player above configured sport capacity with mandatory Admin reason and audit trail."""
    return SessionService(db).admin_capacity_override_check_in(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
