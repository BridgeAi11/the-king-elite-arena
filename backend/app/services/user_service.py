from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import Role, User
from app.repositories.audit_repository import AuditRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    """Admin-only staff and administrator user lifecycle management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditRepository(db)

    def list_users(self, *, role_name: Optional[str] = None, active_only: Optional[bool] = None) -> List[User]:
        return self.users.list_users(role_name=role_name, active_only=active_only)

    def list_roles(self) -> List[Role]:
        return self.users.list_roles()

    def create_user(
        self,
        *,
        payload: UserCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        existing = self.users.get_by_email(payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A user with email '{payload.email}' already exists.",
            )

        role = self.users.get_role_by_name(payload.role_name)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role '{payload.role_name}' does not exist.",
            )

        new_user = self.users.create_user(
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            role=role,
            is_active=payload.is_active,
        )
        self.audit.create(
            action="USER_CREATED",
            resource_type="user",
            resource_id=str(new_user.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"email": new_user.email, "role": role.name, "is_active": new_user.is_active},
        )
        self.db.commit()
        self.db.refresh(new_user)
        return self.users.get_by_id(new_user.id) or new_user

    def update_user(
        self,
        *,
        user_id: uuid.UUID,
        payload: UserUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        target = self.users.get_by_id(user_id)
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        if target.id == actor.id and payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account.",
            )

        changes = {}
        if payload.full_name is not None:
            target.full_name = payload.full_name.strip()
            changes["full_name"] = target.full_name
        if payload.phone is not None:
            target.phone = payload.phone.strip() if payload.phone else None
            changes["phone"] = target.phone
        if payload.is_active is not None:
            target.is_active = payload.is_active
            changes["is_active"] = target.is_active
        if payload.role_name is not None:
            new_role = self.users.get_role_by_name(payload.role_name)
            if new_role is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Role '{payload.role_name}' does not exist.",
                )
            if target.id == actor.id and new_role.name != "ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Administrators cannot demote their own role.",
                )
            target.role_id = new_role.id
            target.role = new_role
            changes["role"] = new_role.name

        self.audit.create(
            action="USER_UPDATED",
            resource_type="user",
            resource_id=str(target.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        return self.users.get_by_id(target.id) or target

    def reset_password(
        self,
        *,
        user_id: uuid.UUID,
        new_password: str,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        target = self.users.get_by_id(user_id)
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        target.password_hash = hash_password(new_password)
        self.audit.create(
            action="USER_PASSWORD_RESET",
            resource_type="user",
            resource_id=str(target.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"target_email": target.email},
        )
        self.db.commit()
