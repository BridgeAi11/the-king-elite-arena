"""Export all SQLAlchemy ORM models so Alembic and metadata discovery find all 19 tables."""

from app.models.auth import Role, User
from app.models.base import Base
from app.models.biometric import BiometricDevice, BiometricEvent
from app.models.booking import Booking, BookingParticipant, BookingSequence
from app.models.customer import Biometric, Customer
from app.models.facility import FacilityCapacity, PricingRule, Sport
from app.models.membership import CustomerMembership, MembershipPlan, MembershipTransaction
from app.models.payment import (
    Invoice,
    InvoiceItem,
    InvoiceSequence,
    Payment,
    PaymentSequence,
)
from app.models.session import (
    AttendanceEvent,
    PlayingSession,
    SessionCharge,
    SessionExtension,
    SessionSequence,
)
from app.models.system import (
    AuditLog,
    Notification,
    NotificationSetting,
    NotificationTemplate,
    SystemBootstrapState,
)
from app.models.website import FacilityInfo, PublicEnquiry, SiteSetting

__all__ = [
    "Base",
    "Role",
    "User",
    "Customer",
    "Biometric",
    "BiometricDevice",
    "BiometricEvent",
    "Sport",
    "FacilityCapacity",
    "PricingRule",
    "Booking",
    "BookingParticipant",
    "BookingSequence",
    "MembershipPlan",
    "CustomerMembership",
    "MembershipTransaction",
    "Payment",
    "PaymentSequence",
    "Invoice",
    "InvoiceItem",
    "InvoiceSequence",
    "PlayingSession",
    "SessionSequence",
    "AttendanceEvent",
    "SessionCharge",
    "SessionExtension",
    "Notification",
    "NotificationTemplate",
    "NotificationSetting",
    "AuditLog",
    "SystemBootstrapState",
    "SiteSetting",
    "FacilityInfo",
    "PublicEnquiry",
]
