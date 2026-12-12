import logging
from typing import Optional
import uuid

from app.core.config import settings
from app.integrations.notification.base import NotificationProvider, NotificationSendResult

logger = logging.getLogger(__name__)


class MockSMSProvider(NotificationProvider):
    """Development SMS gateway simulator reading credentials from environment variables."""

    PROVIDER_NAME = "mock_sms"

    def send(
        self, *, channel: str, recipient_phone: str, message_body: str
    ) -> NotificationSendResult:
        if not settings.SMS_API_KEY:
            return NotificationSendResult(
                success=False,
                provider_name=self.PROVIDER_NAME,
                error_message="SMS_API_KEY is not configured in environment.",
            )
        cleaned_phone = recipient_phone.strip()
        if cleaned_phone in ("0000000000", "9999999999_FAIL") or "[FORCE_FAIL]" in message_body:
            return NotificationSendResult(
                success=False,
                provider_name=self.PROVIDER_NAME,
                error_message="Simulated SMS carrier delivery failure.",
            )
        msg_id = f"MOCK-SMS-{uuid.uuid4().hex[:12].upper()}"
        logger.info("Mock SMS sent [%s] -> %s (%s)", settings.NOTIFICATION_SENDER_ID, cleaned_phone, msg_id)
        return NotificationSendResult(
            success=True,
            provider_name=self.PROVIDER_NAME,
            provider_message_id=msg_id,
        )


class MockWhatsAppProvider(NotificationProvider):
    """Development WhatsApp Business API simulator reading credentials from environment variables."""

    PROVIDER_NAME = "mock_whatsapp"

    def send(
        self, *, channel: str, recipient_phone: str, message_body: str
    ) -> NotificationSendResult:
        if not settings.WHATSAPP_API_KEY:
            return NotificationSendResult(
                success=False,
                provider_name=self.PROVIDER_NAME,
                error_message="WHATSAPP_API_KEY is not configured in environment.",
            )
        cleaned_phone = recipient_phone.strip()
        if cleaned_phone in ("0000000000", "9999999999_FAIL") or "[FORCE_FAIL]" in message_body:
            return NotificationSendResult(
                success=False,
                provider_name=self.PROVIDER_NAME,
                error_message="Simulated WhatsApp gateway delivery failure.",
            )
        msg_id = f"MOCK-WA-{uuid.uuid4().hex[:12].upper()}"
        logger.info(
            "Mock WhatsApp sent [%s] -> %s (%s)",
            settings.NOTIFICATION_SENDER_ID,
            cleaned_phone,
            msg_id,
        )
        return NotificationSendResult(
            success=True,
            provider_name=self.PROVIDER_NAME,
            provider_message_id=msg_id,
        )


def get_notification_provider(
    channel: str, provider_name: Optional[str] = None
) -> NotificationProvider:
    """Resolve channel provider (reads credentials only from environment config)."""
    _ = provider_name or settings.NOTIFICATION_PROVIDER
    if channel.upper() == "WHATSAPP":
        return MockWhatsAppProvider()
    return MockSMSProvider()
