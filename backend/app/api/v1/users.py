from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.user import RoleRead, UserCreate, UserRead, UserResetPassword, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Staff & User Management"])


@router.get("/roles", response_model=List[RoleRead])
def list_roles(
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> List[RoleRead]:
    """List available RBAC roles (Admin only)."""
    return [RoleRead.model_validate(role) for role in UserService(db).list_roles()]


@router.get("", response_model=List[UserRead])
def list_users(
    role_name: Optional[str] = Query(default=None, pattern="^(ADMIN|STAFF)$"),
    active_only: Optional[bool] = Query(default=None),
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> List[UserRead]:
    """List facility staff and admin accounts (Admin only)."""
    users = UserService(db).list_users(role_name=role_name, active_only=active_only)
    return [UserRead.model_validate(user) for user in users]


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> UserRead:
    """Create a new Admin or Staff account (Admin only)."""
    user = UserService(db).create_user(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> UserRead:
    """Update a staff or admin account's profile, role, or active status (Admin only)."""
    user = UserService(db).update_user(
        user_id=user_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return UserRead.model_validate(user)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_200_OK)
def reset_user_password(
    user_id: uuid.UUID,
    payload: UserResetPassword,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> dict:
    """Reset a user's password (Admin only)."""
    UserService(db).reset_password(
        user_id=user_id,
        new_password=payload.new_password,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return {"message": "User password reset successfully."}
