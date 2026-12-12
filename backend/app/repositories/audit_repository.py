from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.system import AuditLog


class AuditRepository:
    """Persists immutable security and operational audit log entries."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        actor_user_id: Optional[uuid.UUID] = None,
        actor_role: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent[:255] if user_agent else None,
            details=details or {},
        )
        self.db.add(entry)
        return entry

    def list_logs(
        self,
        *,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        actor_user_id: Optional[uuid.UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
        if action:
            stmt = stmt.where(AuditLog.action == action.strip().upper())
        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type.strip().lower())
        if actor_user_id:
            stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
        if date_from:
            stmt = stmt.where(AuditLog.created_at >= date_from)
        if date_to:
            stmt = stmt.where(AuditLog.created_at <= date_to)
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    AuditLog.action.ilike(term),
                    AuditLog.resource_type.ilike(term),
                    AuditLog.resource_id.ilike(term),
                    AuditLog.ip_address.ilike(term),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
