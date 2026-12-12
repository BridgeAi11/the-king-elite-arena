from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.auth import Role, User


class UserRepository:
    """Database access operations for users and roles."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        stmt = select(User).options(joinedload(User.role)).where(User.id == user_id)
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).options(joinedload(User.role)).where(User.email == email.lower().strip())
        return self.db.scalar(stmt)

    def list_users(self, *, role_name: Optional[str] = None, active_only: Optional[bool] = None) -> List[User]:
        stmt = select(User).options(joinedload(User.role)).order_by(User.created_at.desc())
        if role_name:
            stmt = stmt.join(User.role).where(Role.name == role_name.upper())
        if active_only is not None:
            stmt = stmt.where(User.is_active.is_(active_only))
        return list(self.db.scalars(stmt).unique().all())

    def list_roles(self) -> List[Role]:
        stmt = select(Role).order_by(Role.name.asc())
        return list(self.db.scalars(stmt).all())

    def get_role_by_name(self, role_name: str) -> Optional[Role]:
        stmt = select(Role).where(Role.name == role_name.upper())
        return self.db.scalar(stmt)

    def create_user(
        self,
        *,
        full_name: str,
        email: str,
        phone: Optional[str],
        password_hash: str,
        role: Role,
        is_active: bool = True,
    ) -> User:
        user = User(
            full_name=full_name.strip(),
            email=email.lower().strip(),
            phone=phone.strip() if phone else None,
            password_hash=password_hash,
            role_id=role.id,
            is_active=is_active,
        )
        self.db.add(user)
        self.db.flush()
        user.role = role
        return user
