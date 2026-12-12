from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import User
from app.repositories.audit_repository import AuditRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse
from app.schemas.user import UserRead


class AuthService:
    """Authentication, token issuance, and password management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditRepository(db)

    def authenticate_user(
        self,
        *,
        email: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> TokenResponse:
        normalized_email = email.lower().strip()
        user = self.users.get_by_email(normalized_email)

        if user is None or not verify_password(password, user.password_hash):
            self.audit.create(
                action="AUTH_LOGIN_FAILED",
                resource_type="auth",
                resource_id=normalized_email,
                actor_user_id=user.id if user else None,
                actor_role=user.role.name if user and user.role else None,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"reason": "invalid_credentials", "email": normalized_email},
            )
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if not user.is_active:
            self.audit.create(
                action="AUTH_LOGIN_BLOCKED",
                resource_type="auth",
                resource_id=str(user.id),
                actor_user_id=user.id,
                actor_role=user.role.name,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"reason": "account_inactive", "email": normalized_email},
            )
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated. Contact your facility administrator.",
            )

        user.last_login_at = datetime.now(timezone.utc)
        token = create_access_token(
            subject=str(user.id),
            role=user.role.name,
            extra_claims={"email": user.email, "name": user.full_name},
        )
        self.audit.create(
            action="AUTH_LOGIN_SUCCESS",
            resource_type="auth",
            resource_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"email": user.email},
        )
        self.db.commit()
        self.db.refresh(user)

        return TokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            user=UserRead.model_validate(user),
        )

    def record_logout(
        self,
        *,
        user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        self.audit.create(
            action="AUTH_LOGOUT",
            resource_type="auth",
            resource_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"email": user.email},
        )
        self.db.commit()

    def change_password(
        self,
        *,
        user: User,
        current_password: str,
        new_password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        user.password_hash = hash_password(new_password)
        self.audit.create(
            action="AUTH_PASSWORD_CHANGED",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            actor_role=user.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"email": user.email},
        )
        self.db.commit()
