"""Temporary one-time protected production bootstrap endpoint for Admin and Staff accounts."""

from __future__ import annotations

import hmac
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import SlidingWindowRateLimiter, get_client_ip
from app.core.security import hash_password
from app.manage_users import WEAK_DEV_PASSWORDS, ensure_roles
from app.models.auth import Role, User
from app.models.system import SystemBootstrapState
from app.repositories.audit_repository import AuditRepository

BOOTSTRAP_KEY = "initial_user_bootstrap"
MIN_BOOTSTRAP_SECRET_LEN = 32

router = APIRouter(prefix="/internal", tags=["Internal Bootstrap"])
bootstrap_rate_limiter = SlidingWindowRateLimiter(max_attempts=5, window_seconds=60)


class BootstrapAccountSpec(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=128)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)

    @field_validator("password")
    @classmethod
    def reject_weak_passwords(cls, value: str) -> str:
        if value in WEAK_DEV_PASSWORDS:
            raise ValueError("Weak development/default passwords are not permitted.")
        return value


class BootstrapUsersRequest(BaseModel):
    admin: Optional[BootstrapAccountSpec] = None
    staff: Optional[BootstrapAccountSpec] = None

    @model_validator(mode="after")
    def validate_accounts(self) -> "BootstrapUsersRequest":
        if self.admin is None and self.staff is None:
            raise ValueError("Provide at least one account specification (admin and/or staff).")
        if self.admin is not None and self.staff is not None:
            if self.admin.email.lower().strip() == self.staff.email.lower().strip():
                raise ValueError("Admin and Staff email addresses must be distinct.")
        return self


class BootstrapAccountResult(BaseModel):
    email: EmailStr
    role: Literal["ADMIN", "STAFF"]
    action: Literal["created", "password_reset"]
    is_active: bool


class BootstrapUsersResponse(BaseModel):
    status: Literal["completed"]
    permanently_disabled: bool
    admin: Optional[BootstrapAccountResult] = None
    staff: Optional[BootstrapAccountResult] = None
    next_step: str


def _verify_bootstrap_secret(
    *,
    provided_secret: Optional[str],
    request: Request,
    db: Session,
) -> None:
    configured = (settings.USER_BOOTSTRAP_SECRET or "").strip()
    if not configured:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bootstrap endpoint is disabled.",
        )
    if len(configured) < MIN_BOOTSTRAP_SECRET_LEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="USER_BOOTSTRAP_SECRET must be at least 32 characters.",
        )

    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent")
    bootstrap_rate_limiter.check(client_ip)

    candidate = (provided_secret or "").strip()
    if not candidate or not hmac.compare_digest(
        candidate.encode("utf-8"), configured.encode("utf-8")
    ):
        AuditRepository(db).create(
            action="USER_BOOTSTRAP_UNAUTHORIZED",
            resource_type="system_bootstrap",
            resource_id=BOOTSTRAP_KEY,
            actor_user_id=None,
            actor_role="UNAUTHENTICATED",
            ip_address=client_ip,
            user_agent=user_agent,
            details={"reason": "missing_or_invalid_secret"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bootstrap secret.",
        )


def _apply_account(
    db: Session,
    *,
    role_name: Literal["ADMIN", "STAFF"],
    spec: BootstrapAccountSpec,
    default_full_name: str,
    roles_by_name: dict[str, Role],
    client_ip: str,
    user_agent: Optional[str],
) -> BootstrapAccountResult:
    normalized_email = spec.email.lower().strip()
    existing_by_email = db.scalar(
        select(User).options(joinedload(User.role)).where(User.email == normalized_email)
    )
    audit = AuditRepository(db)

    if existing_by_email is not None:
        current_role = existing_by_email.role.name if existing_by_email.role else None
        if current_role != role_name:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{normalized_email}' already belongs to role '{current_role}'.",
            )
        existing_by_email.password_hash = hash_password(spec.password)
        existing_by_email.is_active = True
        if spec.full_name:
            existing_by_email.full_name = spec.full_name.strip()
        audit.create(
            action="USER_PASSWORD_RESET",
            resource_type="user",
            resource_id=str(existing_by_email.id),
            actor_user_id=None,
            actor_role="BOOTSTRAP",
            ip_address=client_ip,
            user_agent=user_agent,
            details={
                "target_email": existing_by_email.email,
                "role": role_name,
                "source": "one_time_bootstrap",
            },
        )
        return BootstrapAccountResult(
            email=existing_by_email.email,
            role=role_name,
            action="password_reset",
            is_active=existing_by_email.is_active,
        )

    existing_role_users = list(
        db.scalars(select(User).join(User.role).where(Role.name == role_name)).all()
    )
    if existing_role_users:
        existing_emails = ", ".join(u.email for u in existing_role_users)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"An existing {role_name} account already exists ({existing_emails}). "
                f"Provide that email to reset its password instead of creating a duplicate {role_name} account."
            ),
        )

    new_user = User(
        full_name=(spec.full_name or default_full_name).strip(),
        email=normalized_email,
        password_hash=hash_password(spec.password),
        role_id=roles_by_name[role_name].id,
        is_active=True,
    )
    db.add(new_user)
    db.flush()
    audit.create(
        action="USER_CREATED",
        resource_type="user",
        resource_id=str(new_user.id),
        actor_user_id=None,
        actor_role="BOOTSTRAP",
        ip_address=client_ip,
        user_agent=user_agent,
        details={
            "email": new_user.email,
            "role": role_name,
            "source": "one_time_bootstrap",
        },
    )
    return BootstrapAccountResult(
        email=new_user.email,
        role=role_name,
        action="created",
        is_active=new_user.is_active,
    )


@router.post(
    "/bootstrap-users",
    response_model=BootstrapUsersResponse,
    include_in_schema=False,
)
def bootstrap_users(
    payload: BootstrapUsersRequest,
    request: Request,
    x_bootstrap_secret: Optional[str] = Header(default=None, alias="X-Bootstrap-Secret"),
    db: Session = Depends(get_db),
) -> BootstrapUsersResponse:
    """
    Temporary one-time protected endpoint to create missing Admin/Staff accounts or
    rotate their passwords using Argon2, then permanently disable itself in PostgreSQL.
    """
    _verify_bootstrap_secret(provided_secret=x_bootstrap_secret, request=request, db=db)

    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent")
    audit = AuditRepository(db)

    already_completed = db.scalar(
        select(SystemBootstrapState).where(SystemBootstrapState.bootstrap_key == BOOTSTRAP_KEY)
    )
    if already_completed is not None:
        audit.create(
            action="USER_BOOTSTRAP_REPLAY_BLOCKED",
            resource_type="system_bootstrap",
            resource_id=BOOTSTRAP_KEY,
            actor_user_id=None,
            actor_role="BOOTSTRAP",
            ip_address=client_ip,
            user_agent=user_agent,
            details={"reason": "already_completed"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="One-time user bootstrap has already been completed and is permanently disabled.",
        )

    lock_row = SystemBootstrapState(
        bootstrap_key=BOOTSTRAP_KEY,
        completed_by_ip=client_ip,
        details={"status": "pending"},
    )
    db.add(lock_row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="One-time user bootstrap has already been completed and is permanently disabled.",
        )

    try:
        roles_by_name = ensure_roles(db)
        admin_result = (
            _apply_account(
                db,
                role_name="ADMIN",
                spec=payload.admin,
                default_full_name=settings.SEED_ADMIN_NAME,
                roles_by_name=roles_by_name,
                client_ip=client_ip,
                user_agent=user_agent,
            )
            if payload.admin is not None
            else None
        )
        staff_result = (
            _apply_account(
                db,
                role_name="STAFF",
                spec=payload.staff,
                default_full_name=settings.SEED_STAFF_NAME,
                roles_by_name=roles_by_name,
                client_ip=client_ip,
                user_agent=user_agent,
            )
            if payload.staff is not None
            else None
        )

        summary_details = {
            "admin": admin_result.model_dump() if admin_result else None,
            "staff": staff_result.model_dump() if staff_result else None,
        }
        lock_row.details = summary_details
        audit.create(
            action="USER_BOOTSTRAP_COMPLETED",
            resource_type="system_bootstrap",
            resource_id=BOOTSTRAP_KEY,
            actor_user_id=None,
            actor_role="BOOTSTRAP",
            ip_address=client_ip,
            user_agent=user_agent,
            details=summary_details,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return BootstrapUsersResponse(
        status="completed",
        permanently_disabled=True,
        admin=admin_result,
        staff=staff_result,
        next_step="Remove USER_BOOTSTRAP_SECRET from Render environment variables and redeploy.",
    )
