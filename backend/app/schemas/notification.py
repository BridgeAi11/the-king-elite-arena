from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, Field

NotificationChannel = Literal["SMS", "WHATSAPP"]


class NotificationTemplateCreate(BaseModel):
    event_type: str = Field(..., min_length=2, max_length=48)
    channel: NotificationChannel
    name: str = Field(..., min_length=2, max_length=120)
    body_template: str = Field(..., min_length=5, max_length=2000)
    is_active: bool = True


class NotificationTemplateUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    body_template: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    is_active: Optional[bool] = None


class NotificationTemplateRead(BaseModel):
    id: uuid.UUID
    event_type: str
    channel: str
    name: str
    body_template: str
    is_active: bool
    updated_by: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime


class NotificationSettingUpdate(BaseModel):
    sms_enabled: Optional[bool] = None
    whatsapp_enabled: Optional[bool] = None
    sms_provider: Optional[str] = Field(default=None, max_length=64)
    whatsapp_provider: Optional[str] = Field(default=None, max_length=64)
    expiry_reminder_days: Optional[int] = Field(default=None, ge=1, le=60)
    low_balance_threshold_minutes: Optional[int] = Field(default=None, ge=15, le=1200)
    auto_send_booking_confirm: Optional[bool] = None
    auto_send_booking_cancel: Optional[bool] = None
    auto_send_membership_confirm: Optional[bool] = None
    auto_send_payment_confirm: Optional[bool] = None
    auto_send_invoice: Optional[bool] = None


class NotificationSettingRead(BaseModel):
    id: uuid.UUID
    sms_enabled: bool
    whatsapp_enabled: bool
    sms_provider: str
    whatsapp_provider: str
    expiry_reminder_days: int
    low_balance_threshold_minutes: int
    auto_send_booking_confirm: bool
    auto_send_booking_cancel: bool
    auto_send_membership_confirm: bool
    auto_send_payment_confirm: bool
    auto_send_invoice: bool
    sms_api_key_configured: bool
    whatsapp_api_key_configured: bool
    sender_id: str
    updated_at: datetime


class NotificationSendRequest(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    booking_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    payment_id: Optional[uuid.UUID] = None
    invoice_id: Optional[uuid.UUID] = None
    channel: NotificationChannel
    event_type: str = Field(..., min_length=2, max_length=48)
    recipient_phone: Optional[str] = Field(default=None, max_length=20)
    variables: Dict[str, Any] = Field(default_factory=dict)
    custom_message: Optional[str] = Field(default=None, max_length=2000)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class NotificationLogRead(BaseModel):
    id: uuid.UUID
    idempotency_key: Optional[str] = None
    customer_id: Optional[uuid.UUID] = None
    customer_name: Optional[str] = None
    booking_id: Optional[uuid.UUID] = None
    customer_membership_id: Optional[uuid.UUID] = None
    payment_id: Optional[uuid.UUID] = None
    invoice_id: Optional[uuid.UUID] = None
    channel: str
    event_type: str
    recipient_phone: str
    message_body: str
    provider_name: str
    provider_message_id: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    retry_count: int
    last_retry_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: datetime


class NotificationRetryRequest(BaseModel):
    override_phone: Optional[str] = Field(default=None, max_length=20)
    override_message: Optional[str] = Field(default=None, max_length=2000)


class ReminderRunResponse(BaseModel):
    expiry_reminders_sent: int
    low_balance_alerts_sent: int
    skipped_duplicates: int
    logs: List[NotificationLogRead]
