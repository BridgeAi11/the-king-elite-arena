from typing import List, Optional
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.system import Notification, NotificationSetting, NotificationTemplate


class NotificationRepository:
    """Data access helpers for notification settings, templates, and delivery logs."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_settings(self) -> Optional[NotificationSetting]:
        return self.db.scalar(select(NotificationSetting).limit(1))

    def list_templates(
        self,
        *,
        event_type: Optional[str] = None,
        channel: Optional[str] = None,
        active_only: bool = False,
    ) -> List[NotificationTemplate]:
        stmt = select(NotificationTemplate).order_by(
            NotificationTemplate.event_type.asc(),
            NotificationTemplate.channel.asc(),
        )
        if event_type:
            stmt = stmt.where(NotificationTemplate.event_type == event_type)
        if channel:
            stmt = stmt.where(NotificationTemplate.channel == channel)
        if active_only:
            stmt = stmt.where(NotificationTemplate.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def get_template_by_id(self, template_id: uuid.UUID) -> Optional[NotificationTemplate]:
        return self.db.get(NotificationTemplate, template_id)

    def get_template_for_event_channel(
        self, event_type: str, channel: str
    ) -> Optional[NotificationTemplate]:
        return self.db.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.event_type == event_type,
                NotificationTemplate.channel == channel,
            )
        )

    def get_by_id(self, notification_id: uuid.UUID) -> Optional[Notification]:
        return self.db.get(Notification, notification_id)

    def get_by_idempotency_key(self, idempotency_key: str) -> Optional[Notification]:
        return self.db.scalar(
            select(Notification).where(Notification.idempotency_key == idempotency_key.strip())
        )

    def list_logs(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        channel: Optional[str] = None,
        event_type: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Notification]:
        stmt = select(Notification).order_by(Notification.created_at.desc())
        if customer_id:
            stmt = stmt.where(Notification.customer_id == customer_id)
        if channel:
            stmt = stmt.where(Notification.channel == channel)
        if event_type:
            stmt = stmt.where(Notification.event_type == event_type)
        if status:
            stmt = stmt.where(Notification.status == status)
        if search and search.strip():
            term = f"%{search.strip()}%"
            cust_ids = select(Customer.id).where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.mobile_number.ilike(term),
                    Customer.customer_code.ilike(term),
                )
            )
            stmt = stmt.where(
                or_(
                    Notification.recipient_phone.ilike(term),
                    Notification.message_body.ilike(term),
                    Notification.event_type.ilike(term),
                    Notification.customer_id.in_(cust_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
