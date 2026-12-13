from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.integrations.notification.mock_provider import get_notification_provider
from app.models.auth import User
from app.models.customer import Customer
from app.models.membership import CustomerMembership
from app.models.system import Notification, NotificationSetting, NotificationTemplate
from app.repositories.audit_repository import AuditRepository
from app.repositories.notification_repository import NotificationRepository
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

IST_TZ = ZoneInfo("Asia/Kolkata")


class _SafeDict(defaultdict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class NotificationService:
    """Provider-abstracted SMS & WhatsApp notification service with templates, idempotency, and retry."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = NotificationRepository(db)
        self.audit = AuditRepository(db)

    def _ensure_settings(self) -> NotificationSetting:
        cfg = self.repo.get_settings()
        if cfg is None:
            cfg = NotificationSetting()
            self.db.add(cfg)
            self.db.commit()
            self.db.refresh(cfg)
        return cfg

    @staticmethod
    def _to_setting_read(cfg: NotificationSetting) -> NotificationSettingRead:
        return NotificationSettingRead(
            id=cfg.id,
            sms_enabled=cfg.sms_enabled,
            whatsapp_enabled=cfg.whatsapp_enabled,
            sms_provider=cfg.sms_provider,
            whatsapp_provider=cfg.whatsapp_provider,
            expiry_reminder_days=cfg.expiry_reminder_days,
            low_balance_threshold_minutes=cfg.low_balance_threshold_minutes,
            auto_send_booking_confirm=cfg.auto_send_booking_confirm,
            auto_send_booking_cancel=cfg.auto_send_booking_cancel,
            auto_send_membership_confirm=cfg.auto_send_membership_confirm,
            auto_send_payment_confirm=cfg.auto_send_payment_confirm,
            auto_send_invoice=cfg.auto_send_invoice,
            sms_api_key_configured=bool(settings.SMS_API_KEY),
            whatsapp_api_key_configured=bool(settings.WHATSAPP_API_KEY),
            sender_id=settings.NOTIFICATION_SENDER_ID or "KINGARENA",
            updated_at=cfg.updated_at,
        )

    @staticmethod
    def _to_template_read(tpl: NotificationTemplate) -> NotificationTemplateRead:
        return NotificationTemplateRead(
            id=tpl.id,
            event_type=tpl.event_type,
            channel=tpl.channel,
            name=tpl.name,
            body_template=tpl.body_template,
            is_active=tpl.is_active,
            updated_by=tpl.updated_by,
            created_at=tpl.created_at,
            updated_at=tpl.updated_at,
        )

    def _to_log_read(
        self, notif: Notification, cust_names: Optional[dict[uuid.UUID, str]] = None
    ) -> NotificationLogRead:
        cust_name = None
        if notif.customer_id:
            if cust_names is not None:
                cust_name = cust_names.get(notif.customer_id)
            else:
                cust = self.db.get(Customer, notif.customer_id)
                cust_name = cust.full_name if cust else None
        return NotificationLogRead(
            id=notif.id,
            idempotency_key=notif.idempotency_key,
            customer_id=notif.customer_id,
            customer_name=cust_name,
            booking_id=notif.booking_id,
            customer_membership_id=notif.customer_membership_id,
            payment_id=notif.payment_id,
            invoice_id=notif.invoice_id,
            channel=notif.channel,
            event_type=notif.event_type,
            recipient_phone=notif.recipient_phone,
            message_body=notif.message_body,
            provider_name=notif.provider_name,
            provider_message_id=notif.provider_message_id,
            status=notif.status,
            error_message=notif.error_message,
            retry_count=notif.retry_count,
            last_retry_at=notif.last_retry_at,
            sent_at=notif.sent_at,
            created_at=notif.created_at,
        )

    def get_settings(self) -> NotificationSettingRead:
        return self._to_setting_read(self._ensure_settings())

    def update_settings(
        self,
        *,
        payload: NotificationSettingUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> NotificationSettingRead:
        cfg = self._ensure_settings()
        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(cfg, field, value)
        cfg.updated_by = actor.id

        self.audit.create(
            action="NOTIFICATION_SETTINGS_UPDATED",
            resource_type="notification_setting",
            resource_id=str(cfg.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        self.db.refresh(cfg)
        return self._to_setting_read(cfg)

    def list_templates(
        self, *, event_type: Optional[str] = None, channel: Optional[str] = None
    ) -> List[NotificationTemplateRead]:
        return [
            self._to_template_read(t)
            for t in self.repo.list_templates(event_type=event_type, channel=channel)
        ]

    def create_template(
        self,
        *,
        payload: NotificationTemplateCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> NotificationTemplateRead:
        evt = payload.event_type.strip().upper()
        existing = self.repo.get_template_for_event_channel(evt, payload.channel)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Template for {evt} ({payload.channel}) already exists.",
            )
        tpl = NotificationTemplate(
            event_type=evt,
            channel=payload.channel,
            name=payload.name.strip(),
            body_template=payload.body_template.strip(),
            is_active=payload.is_active,
            updated_by=actor.id,
        )
        self.db.add(tpl)
        self.db.flush()

        self.audit.create(
            action="NOTIFICATION_TEMPLATE_CREATED",
            resource_type="notification_template",
            resource_id=str(tpl.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"event_type": tpl.event_type, "channel": tpl.channel},
        )
        self.db.commit()
        return self._to_template_read(tpl)

    def update_template(
        self,
        *,
        template_id: uuid.UUID,
        payload: NotificationTemplateUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> NotificationTemplateRead:
        tpl = self.repo.get_template_by_id(template_id)
        if tpl is None:
            raise HTTPException(status_code=404, detail="Notification template not found.")
        changes = {}
        if payload.name is not None:
            tpl.name = payload.name.strip()
            changes["name"] = tpl.name
        if payload.body_template is not None:
            tpl.body_template = payload.body_template.strip()
            changes["body_template"] = tpl.body_template
        if payload.is_active is not None:
            tpl.is_active = payload.is_active
            changes["is_active"] = tpl.is_active
        tpl.updated_by = actor.id

        self.audit.create(
            action="NOTIFICATION_TEMPLATE_UPDATED",
            resource_type="notification_template",
            resource_id=str(tpl.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"event_type": tpl.event_type, "channel": tpl.channel, "changes": changes},
        )
        self.db.commit()
        return self._to_template_read(tpl)

    @staticmethod
    def _render_template(body_template: str, variables: Dict[str, Any]) -> str:
        safe = _SafeDict(str, {k: str(v) for k, v in variables.items() if v is not None})
        return body_template.format_map(safe)

    def send_notification(
        self,
        *,
        payload: NotificationSendRequest,
        actor: Optional[User] = None,
    ) -> NotificationLogRead:
        now_utc = datetime.now(timezone.utc)
        if payload.idempotency_key:
            existing = self.repo.get_by_idempotency_key(payload.idempotency_key)
            if existing is not None:
                return self._to_log_read(existing)

        phone = payload.recipient_phone.strip() if payload.recipient_phone else None
        variables = dict(payload.variables)
        if payload.customer_id:
            cust = self.db.get(Customer, payload.customer_id)
            if cust:
                phone = phone or cust.mobile_number
                variables.setdefault("customer_name", cust.full_name)
                variables.setdefault("customer_code", cust.customer_code)

        if not phone:
            raise HTTPException(status_code=400, detail="recipient_phone or customer_id is required.")

        tpl = self.repo.get_template_for_event_channel(
            payload.event_type.strip().upper(), payload.channel
        )
        if payload.custom_message:
            message_body = self._render_template(payload.custom_message, variables)
        elif tpl and tpl.is_active:
            message_body = self._render_template(tpl.body_template, variables)
        else:
            message_body = self._render_template(
                "Hello {customer_name}, notification for " + payload.event_type, variables
            )

        cfg = self._ensure_settings()
        provider_name = (
            cfg.whatsapp_provider if payload.channel == "WHATSAPP" else cfg.sms_provider
        )
        channel_enabled = (
            cfg.whatsapp_enabled if payload.channel == "WHATSAPP" else cfg.sms_enabled
        )

        notif = Notification(
            idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
            template_id=tpl.id if tpl else None,
            customer_id=payload.customer_id,
            booking_id=payload.booking_id,
            customer_membership_id=payload.customer_membership_id,
            payment_id=payload.payment_id,
            invoice_id=payload.invoice_id,
            channel=payload.channel,
            event_type=payload.event_type.strip().upper(),
            recipient_phone=phone,
            message_body=message_body,
            provider_name=provider_name,
            status="QUEUED",
            payload_json={k: str(v) for k, v in variables.items()},
        )
        self.db.add(notif)
        self.db.flush()

        if not channel_enabled:
            notif.status = "FAILED"
            notif.error_message = f"{payload.channel} channel is disabled in notification settings."
        else:
            provider = get_notification_provider(payload.channel, provider_name)
            res = provider.send(
                channel=payload.channel,
                recipient_phone=phone,
                message_body=message_body,
            )
            notif.provider_name = res.provider_name
            if res.success:
                notif.status = "SENT"
                notif.provider_message_id = res.provider_message_id
                notif.sent_at = now_utc
                notif.error_message = None
            else:
                notif.status = "FAILED"
                notif.error_message = res.error_message or "Delivery failed."

        if actor is not None:
            self.audit.create(
                action="NOTIFICATION_DISPATCHED",
                resource_type="notification",
                resource_id=str(notif.id),
                actor_user_id=actor.id,
                actor_role=actor.role.name,
                details={
                    "channel": notif.channel,
                    "event_type": notif.event_type,
                    "status": notif.status,
                },
            )
        self.db.commit()
        return self._to_log_read(notif)

    def dispatch_event_channels(
        self,
        *,
        event_type: str,
        customer_id: uuid.UUID,
        recipient_phone: str,
        variables: Dict[str, Any],
        idempotency_prefix: str,
        booking_id: Optional[uuid.UUID] = None,
        customer_membership_id: Optional[uuid.UUID] = None,
        payment_id: Optional[uuid.UUID] = None,
        invoice_id: Optional[uuid.UUID] = None,
    ) -> List[NotificationLogRead]:
        """Fire enabled SMS & WhatsApp channels for a domain event safely without failing the caller."""
        cfg = self._ensure_settings()
        auto_flags = {
            "BOOKING_CONFIRMATION": cfg.auto_send_booking_confirm,
            "BOOKING_CANCELLATION": cfg.auto_send_booking_cancel,
            "MEMBERSHIP_PURCHASE": cfg.auto_send_membership_confirm,
            "PAYMENT_CONFIRMATION": cfg.auto_send_payment_confirm,
            "INVOICE_NOTIFICATION": cfg.auto_send_invoice,
        }
        if event_type in auto_flags and not auto_flags[event_type]:
            return []

        results: List[NotificationLogRead] = []
        channels: List[str] = []
        if cfg.sms_enabled:
            channels.append("SMS")
        if cfg.whatsapp_enabled:
            channels.append("WHATSAPP")

        for channel in channels:
            tpl = self.repo.get_template_for_event_channel(event_type, channel)
            if tpl is not None and not tpl.is_active:
                continue
            idem_key = f"{idempotency_prefix}:{channel}"
            if self.repo.get_by_idempotency_key(idem_key) is not None:
                continue
            res = self.send_notification(
                payload=NotificationSendRequest(
                    customer_id=customer_id,
                    booking_id=booking_id,
                    customer_membership_id=customer_membership_id,
                    payment_id=payment_id,
                    invoice_id=invoice_id,
                    channel=channel,  # type: ignore[arg-type]
                    event_type=event_type,
                    recipient_phone=recipient_phone,
                    variables=variables,
                    idempotency_key=idem_key,
                )
            )
            results.append(res)
        return results

    def retry_notification(
        self,
        *,
        notification_id: uuid.UUID,
        payload: NotificationRetryRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> NotificationLogRead:
        now_utc = datetime.now(timezone.utc)
        notif = self.repo.get_by_id(notification_id)
        if notif is None:
            raise HTTPException(status_code=404, detail="Notification log not found.")
        if notif.status == "SENT":
            raise HTTPException(status_code=400, detail="Notification is already SENT.")

        if payload.override_phone and payload.override_phone.strip():
            notif.recipient_phone = payload.override_phone.strip()
        if payload.override_message and payload.override_message.strip():
            notif.message_body = payload.override_message.strip()

        cfg = self._ensure_settings()
        provider_name = (
            cfg.whatsapp_provider if notif.channel == "WHATSAPP" else cfg.sms_provider
        )
        provider = get_notification_provider(notif.channel, provider_name)
        res = provider.send(
            channel=notif.channel,
            recipient_phone=notif.recipient_phone,
            message_body=notif.message_body,
        )
        notif.retry_count += 1
        notif.last_retry_at = now_utc
        notif.provider_name = res.provider_name
        if res.success:
            notif.status = "SENT"
            notif.provider_message_id = res.provider_message_id
            notif.sent_at = now_utc
            notif.error_message = None
        else:
            notif.status = "FAILED"
            notif.error_message = res.error_message or "Retry delivery failed."

        self.audit.create(
            action="NOTIFICATION_RETRIED",
            resource_type="notification",
            resource_id=str(notif.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "retry_count": notif.retry_count,
                "status": notif.status,
            },
        )
        self.db.commit()
        return self._to_log_read(notif)

    def run_membership_reminders(self, *, actor: User) -> ReminderRunResponse:
        """Scan ACTIVE memberships and send idempotent expiry & low-balance notifications."""
        cfg = self._ensure_settings()
        today_ist = datetime.now(IST_TZ).date()
        cutoff_date = today_ist + timedelta(days=cfg.expiry_reminder_days)

        active_memberships = list(
            self.db.scalars(
                select(CustomerMembership)
                .options(
                    joinedload(CustomerMembership.customer),
                    joinedload(CustomerMembership.sport),
                )
                .where(CustomerMembership.status == "ACTIVE")
            )
            .unique()
            .all()
        )

        logs: List[NotificationLogRead] = []
        expiry_sent = 0
        low_bal_sent = 0
        skipped = 0

        for m in active_memberships:
            total_rem_secs = m.remaining_seconds + (m.grace_remaining_seconds or 0)
            hrs = total_rem_secs // 3600
            mins = (total_rem_secs % 3600) // 60
            secs = total_rem_secs % 60
            rem_hrs = f"{hrs}h {mins}m {secs}s" if secs else f"{hrs}h {mins}m"
            variables = {
                "customer_name": m.customer.full_name,
                "plan_name": m.plan_name_snapshot or "Membership",
                "sport_name": m.sport.name if m.sport else "",
                "membership_expiry": m.expiry_date.isoformat(),
                "remaining_hours": rem_hrs,
            }

            if today_ist <= m.expiry_date <= cutoff_date:
                prefix = f"expiry_reminder:{m.id}:{m.expiry_date.isoformat()}"
                sent = self.dispatch_event_channels(
                    event_type="MEMBERSHIP_EXPIRY_REMINDER",
                    customer_id=m.customer_id,
                    recipient_phone=m.customer.mobile_number,
                    variables=variables,
                    idempotency_prefix=prefix,
                    customer_membership_id=m.id,
                )
                if sent:
                    expiry_sent += len(sent)
                    logs.extend(sent)
                else:
                    skipped += 1

            if 0 < total_rem_secs <= cfg.low_balance_threshold_minutes * 60:
                prefix = f"low_balance:{m.id}:{total_rem_secs}"
                sent = self.dispatch_event_channels(
                    event_type="MEMBERSHIP_LOW_BALANCE",
                    customer_id=m.customer_id,
                    recipient_phone=m.customer.mobile_number,
                    variables=variables,
                    idempotency_prefix=prefix,
                    customer_membership_id=m.id,
                )
                if sent:
                    low_bal_sent += len(sent)
                    logs.extend(sent)
                else:
                    skipped += 1

        self.audit.create(
            action="MEMBERSHIP_REMINDERS_TRIGGERED",
            resource_type="notification",
            resource_id="batch",
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            details={
                "expiry_reminders_sent": expiry_sent,
                "low_balance_alerts_sent": low_bal_sent,
                "skipped_duplicates": skipped,
            },
        )
        self.db.commit()
        return ReminderRunResponse(
            expiry_reminders_sent=expiry_sent,
            low_balance_alerts_sent=low_bal_sent,
            skipped_duplicates=skipped,
            logs=logs,
        )

    def list_logs(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        channel: Optional[str] = None,
        event_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[NotificationLogRead]:
        rows = self.repo.list_logs(
            customer_id=customer_id,
            channel=channel,
            event_type=event_type,
            status=status_filter,
            search=search,
            limit=limit,
            offset=offset,
        )
        cust_ids = {n.customer_id for n in rows if n.customer_id is not None}
        cust_names: dict[uuid.UUID, str] = {}
        if cust_ids:
            for c in self.db.scalars(select(Customer).where(Customer.id.in_(cust_ids))).all():
                cust_names[c.id] = c.full_name
        return [self._to_log_read(n, cust_names=cust_names) for n in rows]
