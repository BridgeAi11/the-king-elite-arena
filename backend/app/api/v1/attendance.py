from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.auth import User
from app.schemas.session import AttendanceEventRead
from app.services.session_service import SessionService

router = APIRouter(prefix="/attendance", tags=["Attendance History"])


@router.get("", response_model=List[AttendanceEventRead])
def list_attendance_events(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    session_id: Optional[uuid.UUID] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[AttendanceEventRead]:
    """List immutable attendance and manual correction events."""
    return SessionService(db).list_attendance(
        customer_id=customer_id,
        session_id=session_id,
        event_type=event_type,
    )


@router.get("/{customer_id}", response_model=List[AttendanceEventRead])
def get_customer_attendance(
    customer_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[AttendanceEventRead]:
    """Get attendance history for a specific customer."""
    return SessionService(db).list_attendance(customer_id=customer_id)
