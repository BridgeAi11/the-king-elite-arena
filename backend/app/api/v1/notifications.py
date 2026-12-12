from typing import List, Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.notification import (
    NotificationLogRead,
    NotificationRetryRequest,
    NotificationSendRequest,
    NotificationSettingRead,
    NotificationSettingUpdate,
    NotificationTemplateCreate,
    NotificationTemplateRead,
    NotificationTemplateUpdate,
    ReminderRunResponse,
)
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["SMS & WhatsApp Notifications"])


@router.get("/settings", response_model=NotificationSettingRead)
def get_notification_settings(
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> NotificationSettingRead:
    """View notification provider toggles and reminder thresholds (secrets stay in env vars)."""
    return NotificationService(db).get_settings()


@router.put("/settings", response_model=NotificationSettingRead)
def update_notification_settings(
    payload: NotificationSettingUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> NotificationSettingRead:
    """Update SMS/WhatsApp toggles, auto-send flags, and reminder thresholds (Admin only)."""
    return NotificationService(db).update_settings(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/templates", response_model=List[NotificationTemplateRead])
def list_templates(
    event_type: Optional[str] = Query(default=None),
    channel: Optional[str] = Query(default=None, pattern="^(SMS|WHATSAPP)$"),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[NotificationTemplateRead]:
    """List SMS and WhatsApp message templates."""
    return NotificationService(db).list_templates(event_type=event_type, channel=channel)


@router.post("/templates", response_model=NotificationTemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: NotificationTemplateCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> NotificationTemplateRead:
    """Create a custom notification template (Admin only)."""
    return NotificationService(db).create_template(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/templates/{template_id}", response_model=NotificationTemplateRead)
def update_template(
    template_id: uuid.UUID,
    payload: NotificationTemplateUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> NotificationTemplateRead:
    """Update notification template text or active status (Admin only)."""
    return NotificationService(db).update_template(
        template_id=template_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/logs", response_model=List[NotificationLogRead])
def list_notification_logs(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    channel: Optional[str] = Query(default=None, pattern="^(SMS|WHATSAPP)$"),
    event_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(
        default=None, alias="status", pattern="^(QUEUED|SENT|FAILED)$"
    ),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[NotificationLogRead]:
    """List notification delivery logs with channel, event, status, and search filters."""
    return NotificationService(db).list_logs(
        customer_id=customer_id,
        channel=channel,
        event_type=event_type,
        status_filter=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("/send", response_model=NotificationLogRead, status_code=status.HTTP_201_CREATED)
def send_notification(
    payload: NotificationSendRequest,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> NotificationLogRead:
    """Dispatch a single notification using template variables and idempotency key."""
    return NotificationService(db).send_notification(payload=payload, actor=actor)


@router.post("/run-reminders", response_model=ReminderRunResponse)
def run_membership_reminders(
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> ReminderRunResponse:
    """Trigger idempotent membership expiry & low-remaining-hours notifications (Admin only)."""
    return NotificationService(db).run_membership_reminders(actor=actor)


@router.post("/{notification_id}/retry", response_model=NotificationLogRead)
def retry_notification(
    notification_id: uuid.UUID,
    request: Request,
    payload: Optional[NotificationRetryRequest] = Body(default=None),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> NotificationLogRead:
    """Retry delivery of a FAILED SMS or WhatsApp notification."""
    return NotificationService(db).retry_notification(
        notification_id=notification_id,
        payload=payload or NotificationRetryRequest(),
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
