from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class NotificationSendResult:
    success: bool
    provider_name: str
    provider_message_id: Optional[str] = None
    error_message: Optional[str] = None


class NotificationProvider(ABC):
    """Provider abstraction for SMS and WhatsApp outbound notifications."""

    @abstractmethod
    def send(self, *, channel: str, recipient_phone: str, message_body: str) -> NotificationSendResult:
        """Deliver an SMS or WhatsApp message via configured provider."""
