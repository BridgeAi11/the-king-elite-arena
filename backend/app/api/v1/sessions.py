from typing import List, Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.session import (
    ActiveSessionsResponse,
    CheckInRequest,
    CheckOutRequest,
    ManualCorrectionRequest,
    SessionActionRequest,
    SessionRead,
)
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["Playing Sessions"])


@router.get("", response_model=List[SessionRead])
def list_sessions(
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        pattern="^(NOT_STARTED|ACTIVE|PAUSED|COMPLETED|OVERTIME|CANCELLED)$",
    ),
    sport_id: Optional[uuid.UUID] = Query(default=None),
    customer_id: Optional[uuid.UUID] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[SessionRead]:
    """List playing sessions with optional status, sport, or search filters."""
    return SessionService(db).list_sessions(
        status_filter=status_filter,
        sport_id=sport_id,
        customer_id=customer_id,
        search=search,
    )


@router.get("/active", response_model=ActiveSessionsResponse)
def get_active_sessions(
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> ActiveSessionsResponse:
    """Return active, paused, and overtime sessions with authoritative UTC server time."""
    return SessionService(db).get_active_sessions()


@router.post("/check-in", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
def check_in_player(
    payload: CheckInRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Check a player in (or resume a paused session) while enforcing sport capacity."""
    return SessionService(db).check_in(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/check-out", response_model=SessionRead)
def check_out_player(
    payload: CheckOutRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Check a player out to either pause their session (temporary exit) or complete it."""
    return SessionService(db).check_out(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{session_id}", response_model=SessionRead)
def get_session(
    session_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Get a single playing session with live server-computed elapsed/remaining/overtime timers."""
    return SessionService(db).get_session(session_id)


@router.post("/{session_id}/pause", response_model=SessionRead)
def pause_session(
    session_id: uuid.UUID,
    request: Request,
    payload: Optional[SessionActionRequest] = Body(default=None),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Pause an active or overtime session, preserving remaining allowance."""
    return SessionService(db).pause_session(
        session_id=session_id,
        payload=payload or SessionActionRequest(),
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{session_id}/resume", response_model=SessionRead)
def resume_session(
    session_id: uuid.UUID,
    request: Request,
    payload: Optional[SessionActionRequest] = Body(default=None),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Resume a paused session after checking re-entry rules and sport capacity."""
    return SessionService(db).resume_session(
        session_id=session_id,
        payload=payload or SessionActionRequest(),
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{session_id}/complete", response_model=SessionRead)
def complete_session(
    session_id: uuid.UUID,
    request: Request,
    payload: Optional[SessionActionRequest] = Body(default=None),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Complete a session and record final consumed/overtime minutes."""
    return SessionService(db).complete_session(
        session_id=session_id,
        payload=payload or SessionActionRequest(),
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{session_id}/correct", response_model=SessionRead)
def correct_session(
    session_id: uuid.UUID,
    payload: ManualCorrectionRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Perform an audited manual correction while preserving attendance history."""
    return SessionService(db).correct_session(
        session_id=session_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
