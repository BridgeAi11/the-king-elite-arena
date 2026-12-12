from datetime import date
import secrets
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import bearer_scheme, get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import Role, User
from app.schemas.biometric import (
    BiometricCheckInRequest,
    BiometricCheckOutRequest,
    BiometricDeactivateRequest,
    BiometricDeviceCreate,
    BiometricDeviceHealthResponse,
    BiometricDeviceHeartbeatRequest,
    BiometricDeviceRead,
    BiometricDeviceUpdate,
    BiometricEnrollRequest,
    BiometricEventRead,
    BiometricIdentityRead,
    BiometricVerifyRequest,
    BiometricVerifyResponse,
    BridgeEventIngestRequest,
)
from app.schemas.session import SessionRead
from app.services.biometric_service import BiometricService

router = APIRouter(prefix="/biometrics", tags=["Biometrics & Local Device Bridge"])


def _get_bridge_or_user(
    request: Request,
    x_bridge_api_key: Optional[str] = Header(default=None, alias="X-Bridge-API-Key"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate either an ADMIN/STAFF JWT user or a trusted local biometric bridge via API key."""
    expected_key = (settings.BIOMETRIC_BRIDGE_API_KEY or "").strip()
    if x_bridge_api_key and expected_key and secrets.compare_digest(x_bridge_api_key.strip(), expected_key):
        bridge_actor = db.scalar(
            select(User)
            .options(joinedload(User.role))
            .join(Role, Role.id == User.role_id)
            .where(User.is_active.is_(True), Role.name.in_(["STAFF", "ADMIN"]))
            .order_by(User.created_at.asc())
        )
        if bridge_actor is not None:
            return bridge_actor
        raise HTTPException(status_code=500, detail="No active staff/admin user available for bridge context.")

    user = get_current_user(credentials=credentials, db=db)
    if user.role.name.upper() not in ("ADMIN", "STAFF"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions for biometric bridge operation.",
        )
    return user


# --- Biometric Devices & Health ---


@router.get("/devices", response_model=List[BiometricDeviceRead])
def list_devices(
    active_only: bool = Query(default=False),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[BiometricDeviceRead]:
    """List registered biometric devices and connectivity health."""
    return BiometricService(db).list_devices(active_only=active_only)


@router.post("/devices", response_model=BiometricDeviceRead, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: BiometricDeviceCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BiometricDeviceRead:
    """Register a biometric terminal or local bridge scanner (Admin only)."""
    return BiometricService(db).register_device(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/devices/{device_id}", response_model=BiometricDeviceRead)
def update_device(
    device_id: uuid.UUID,
    payload: BiometricDeviceUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BiometricDeviceRead:
    """Update device configuration or connectivity status (Admin only)."""
    return BiometricService(db).update_device(
        device_id=device_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/devices/{device_id}/health", response_model=BiometricDeviceHealthResponse)
def get_device_health(
    device_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BiometricDeviceHealthResponse:
    """Poll health status of a biometric device."""
    return BiometricService(db).check_device_health(device_id=device_id)


@router.post("/devices/heartbeat", response_model=BiometricDeviceRead)
def device_heartbeat(
    payload: BiometricDeviceHeartbeatRequest,
    actor: User = Depends(_get_bridge_or_user),
    db: Session = Depends(get_db),
) -> BiometricDeviceRead:
    """Receive device heartbeat or disconnect alert from local biometric bridge or Admin/Staff."""
    return BiometricService(db).record_heartbeat(payload=payload, actor=actor)


# --- Customer Biometric Identities ---


@router.get("/identities", response_model=List[BiometricIdentityRead])
def list_identities(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status", pattern="^(ACTIVE|REVOKED)$"),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[BiometricIdentityRead]:
    """List enrolled customer biometric templates (never raw fingerprint images)."""
    return BiometricService(db).list_identities(
        customer_id=customer_id,
        status_filter=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("/enroll", response_model=BiometricIdentityRead, status_code=status.HTTP_201_CREATED)
def enroll_identity(
    payload: BiometricEnrollRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BiometricIdentityRead:
    """Enroll a customer biometric identity with explicit consent (Admin only)."""
    return BiometricService(db).enroll_identity(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/identities/{biometric_id}/deactivate", response_model=BiometricIdentityRead)
def deactivate_identity(
    biometric_id: uuid.UUID,
    payload: BiometricDeactivateRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BiometricIdentityRead:
    """Deactivate / revoke an enrolled biometric identity (Admin only)."""
    return BiometricService(db).deactivate_identity(
        biometric_id=biometric_id,
        reason=payload.reason,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


# --- Verification, Check-in/out & Bridge Ingestion ---


@router.post("/verify", response_model=BiometricVerifyResponse)
def verify_scan(
    payload: BiometricVerifyRequest,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> BiometricVerifyResponse:
    """Simulate or perform fingerprint identification against enrolled templates."""
    return BiometricService(db).verify_scan(payload=payload, actor=actor)


@router.post("/check-in", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
def biometric_check_in(
    payload: BiometricCheckInRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Check in via biometric verification or authorized manual fallback on device failure."""
    return BiometricService(db).biometric_check_in(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/check-out", response_model=SessionRead)
def biometric_check_out(
    payload: BiometricCheckOutRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> SessionRead:
    """Check out (complete or pause) via biometric verification or manual fallback."""
    return BiometricService(db).biometric_check_out(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/bridge/events")
def ingest_bridge_event(
    payload: BridgeEventIngestRequest,
    request: Request,
    actor: User = Depends(_get_bridge_or_user),
    db: Session = Depends(get_db),
) -> dict:
    """Authenticated webhook for the standalone local biometric bridge to push scan events."""
    return BiometricService(db).ingest_bridge_event(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/events", response_model=List[BiometricEventRead])
def list_biometric_events(
    device_code: Optional[str] = Query(default=None),
    customer_id: Optional[uuid.UUID] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    verification_result: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[BiometricEventRead]:
    """List immutable biometric events, verification attempts, device errors, and manual fallbacks."""
    return BiometricService(db).list_events(
        device_code=device_code,
        customer_id=customer_id,
        event_type=event_type,
        verification_result=verification_result,
        date_from=date_from,
        date_to=date_to,
        search=search,
        limit=limit,
        offset=offset,
    )
