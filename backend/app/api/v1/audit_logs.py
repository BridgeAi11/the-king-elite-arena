from datetime import date, datetime, time, timezone
from typing import Any, Dict, List, Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.auth import User
from app.repositories.audit_repository import AuditRepository

router = APIRouter(prefix="/audit-logs", tags=["Security Audit Logs"])
IST_TZ = ZoneInfo("Asia/Kolkata")


class AuditLogRead(BaseModel):
    id: uuid.UUID
    actor_user_id: Optional[uuid.UUID] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    details: Dict[str, Any]
    created_at: datetime


@router.get("", response_model=List[AuditLogRead])
def list_audit_logs(
    action: Optional[str] = Query(default=None, max_length=64),
    resource_type: Optional[str] = Query(default=None, max_length=64),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> List[AuditLogRead]:
    """Retrieve immutable security and operational audit trail (Admin only)."""
    dt_from = (
        datetime.combine(date_from, time.min, tzinfo=IST_TZ).astimezone(timezone.utc)
        if date_from
        else None
    )
    dt_to = (
        datetime.combine(date_to, time.max, tzinfo=IST_TZ).astimezone(timezone.utc)
        if date_to
        else None
    )
    rows = AuditRepository(db).list_logs(
        action=action,
        resource_type=resource_type,
        date_from=dt_from,
        date_to=dt_to,
        search=search,
        limit=limit,
        offset=offset,
    )
    actor_ids = {r.actor_user_id for r in rows if r.actor_user_id is not None}
    actor_names = (
        {
            u.id: u.full_name
            for u in db.scalars(select(User).where(User.id.in_(actor_ids))).all()
        }
        if actor_ids
        else {}
    )
    return [
        AuditLogRead(
            id=r.id,
            actor_user_id=r.actor_user_id,
            actor_name=actor_names.get(r.actor_user_id) if r.actor_user_id else None,
            actor_role=r.actor_role,
            action=r.action,
            resource_type=r.resource_type,
            resource_id=r.resource_id,
            ip_address=r.ip_address,
            details=r.details,
            created_at=r.created_at,
        )
        for r in rows
    ]
