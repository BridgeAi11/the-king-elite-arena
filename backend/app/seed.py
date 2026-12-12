"""Idempotent seed script for development roles, users, and initial sports."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.auth import Role, User
from app.models.biometric import BiometricDevice
from app.models.facility import FacilityCapacity, PricingRule, Sport
from app.models.system import NotificationSetting, NotificationTemplate
from app.models.website import FacilityInfo, SiteSetting


DEFAULT_ROLES = [
    {
        "name": "ADMIN",
        "description": "Full facility administrator access",
        "permissions": {
            "staff": ["read", "create", "update", "reset_password"],
            "customers": ["read", "create", "update"],
            "bookings": ["read", "create", "update", "cancel"],
            "sports": ["read", "create", "update"],
            "capacity": ["read", "update", "override"],
            "memberships": ["read", "create", "update", "adjust"],
            "biometrics": ["read", "register", "revoke", "verify"],
            "sessions": ["read", "check_in", "check_out", "pause", "resume", "correct", "extend"],
            "payments": ["read", "collect", "verify_upi", "refund", "waive"],
            "notifications": ["read", "create", "update", "retry"],
            "reports": ["read"],
            "audit_logs": ["read"],
        },
    },
    {
        "name": "STAFF",
        "description": "Front desk operational staff access",
        "permissions": {
            "customers": ["read", "create", "update"],
            "bookings": ["read", "create", "update"],
            "memberships": ["read", "assign"],
            "biometrics": ["read", "verify"],
            "sessions": ["read", "check_in", "check_out", "pause", "resume", "extend"],
            "payments": ["read", "collect", "verify_upi"],
            "notifications": ["read", "retry"],
        },
    },
]

DEFAULT_SPORTS = [
    {
        "name": "Badminton",
        "slug": "badminton",
        "description": "Shared indoor badminton courts managed via sport-level player capacity.",
        "hourly_rate": Decimal("250.00"),
        "overtime_rate_per_hour": Decimal("300.00"),
        "membership_eligible": True,
        "max_players": 20,
    },
    {
        "name": "Pickleball",
        "slug": "pickleball",
        "description": "Shared pickleball courts managed via sport-level player capacity.",
        "hourly_rate": Decimal("300.00"),
        "overtime_rate_per_hour": Decimal("350.00"),
        "membership_eligible": True,
        "max_players": 12,
    },
]


DEFAULT_NOTIFICATION_TEMPLATES = [
    (
        "BOOKING_CONFIRMATION",
        "SMS",
        "Booking Confirmed (SMS)",
        "Hi {customer_name}, your {sport_name} booking {booking_reference} on {booking_date} ({duration_display}) is confirmed at The King Elite Arena.",
    ),
    (
        "BOOKING_CONFIRMATION",
        "WHATSAPP",
        "Booking Confirmed (WhatsApp)",
        "Hello {customer_name}! Your {sport_name} booking *{booking_reference}* for {booking_date} ({duration_display}) is confirmed. See you on court!",
    ),
    (
        "BOOKING_CANCELLATION",
        "SMS",
        "Booking Cancelled (SMS)",
        "Hi {customer_name}, booking {booking_reference} for {sport_name} has been cancelled. Contact front desk for queries.",
    ),
    (
        "BOOKING_CANCELLATION",
        "WHATSAPP",
        "Booking Cancelled (WhatsApp)",
        "Hello {customer_name}, your booking *{booking_reference}* ({sport_name}) has been cancelled.",
    ),
    (
        "MEMBERSHIP_PURCHASE",
        "SMS",
        "Membership Activated (SMS)",
        "Hi {customer_name}, your {plan_name} ({sport_name}) membership is active with {remaining_hours} remaining until {membership_expiry}.",
    ),
    (
        "MEMBERSHIP_PURCHASE",
        "WHATSAPP",
        "Membership Activated (WhatsApp)",
        "Welcome {customer_name}! Plan *{plan_name}* ({sport_name}) is active. Balance: {remaining_hours}, Valid until: {membership_expiry}.",
    ),
    (
        "MEMBERSHIP_EXPIRY_REMINDER",
        "SMS",
        "Membership Expiry Reminder (SMS)",
        "Reminder {customer_name}: your {plan_name} ({sport_name}) membership expires on {membership_expiry} ({remaining_hours} left).",
    ),
    (
        "MEMBERSHIP_EXPIRY_REMINDER",
        "WHATSAPP",
        "Membership Expiry Reminder (WhatsApp)",
        "Hi {customer_name}, your *{plan_name}* membership expires on *{membership_expiry}* with {remaining_hours} unused. Renew at the desk!",
    ),
    (
        "MEMBERSHIP_LOW_BALANCE",
        "SMS",
        "Low Membership Balance (SMS)",
        "Alert {customer_name}: your {plan_name} ({sport_name}) balance is low ({remaining_hours} remaining, expires {membership_expiry}).",
    ),
    (
        "MEMBERSHIP_LOW_BALANCE",
        "WHATSAPP",
        "Low Membership Balance (WhatsApp)",
        "Hi {customer_name}, low balance alert on *{plan_name}*: only {remaining_hours} left (expires {membership_expiry}).",
    ),
    (
        "PAYMENT_CONFIRMATION",
        "SMS",
        "Payment Receipt (SMS)",
        "Thank you {customer_name}! Received Rs.{payment_amount} via {payment_method} (Receipt {receipt_number}).",
    ),
    (
        "PAYMENT_CONFIRMATION",
        "WHATSAPP",
        "Payment Receipt (WhatsApp)",
        "Payment confirmed for *{customer_name}*: Rs.{payment_amount} via {payment_method}. Receipt: *{receipt_number}*.",
    ),
    (
        "INVOICE_NOTIFICATION",
        "SMS",
        "Invoice Issued (SMS)",
        "Hi {customer_name}, invoice {invoice_number} for Rs.{invoice_total} (Balance Due: Rs.{balance_due}) has been generated.",
    ),
    (
        "INVOICE_NOTIFICATION",
        "WHATSAPP",
        "Invoice Issued (WhatsApp)",
        "Hello {customer_name}, your invoice *{invoice_number}* for Rs.{invoice_total} (Due: Rs.{balance_due}) is ready at The King Elite Arena.",
    ),
]


def seed_database(db: Session) -> dict:
    """Seed base roles, development Admin/Staff users, and default sports."""
    roles_by_name: dict[str, Role] = {}
    for role_data in DEFAULT_ROLES:
        role = db.scalar(select(Role).where(Role.name == role_data["name"]))
        if role is None:
            role = Role(**role_data)
            db.add(role)
            db.flush()
        else:
            role.description = role_data["description"]
            role.permissions = role_data["permissions"]
        roles_by_name[role.name] = role

    seed_users = [
        {
            "email": settings.SEED_ADMIN_EMAIL.lower().strip(),
            "full_name": settings.SEED_ADMIN_NAME,
            "password": settings.SEED_ADMIN_PASSWORD,
            "role": roles_by_name["ADMIN"],
        },
        {
            "email": settings.SEED_STAFF_EMAIL.lower().strip(),
            "full_name": settings.SEED_STAFF_NAME,
            "password": settings.SEED_STAFF_PASSWORD,
            "role": roles_by_name["STAFF"],
        },
    ]

    created_users = []
    for user_data in seed_users:
        existing = db.scalar(select(User).where(User.email == user_data["email"]))
        if existing is None:
            user = User(
                full_name=user_data["full_name"],
                email=user_data["email"],
                password_hash=hash_password(user_data["password"]),
                role_id=user_data["role"].id,
                is_active=True,
            )
            db.add(user)
            db.flush()
            created_users.append(user.email)

    created_sports = []
    for sport_data in DEFAULT_SPORTS:
        sport = db.scalar(select(Sport).where(Sport.slug == sport_data["slug"]))
        if sport is None:
            sport = Sport(
                name=sport_data["name"],
                slug=sport_data["slug"],
                description=sport_data["description"],
                hourly_rate=sport_data["hourly_rate"],
                overtime_rate_per_hour=sport_data["overtime_rate_per_hour"],
                membership_eligible=sport_data["membership_eligible"],
                is_active=True,
            )
            db.add(sport)
            db.flush()
            db.add(
                FacilityCapacity(
                    sport_id=sport.id,
                    max_players=sport_data["max_players"],
                    allow_admin_override=True,
                )
            )
            db.add(
                PricingRule(
                    sport_id=sport.id,
                    rule_name=f"{sport_data['name']} Standard Pricing",
                    hourly_rate=sport_data["hourly_rate"],
                    billing_increment_minutes=30,
                    minimum_charge=sport_data["hourly_rate"],
                    grace_period_minutes=10,
                    overtime_billing_unit_minutes=30,
                    overtime_rate_per_hour=sport_data["overtime_rate_per_hour"],
                    fixed_penalty_amount=Decimal("0.00"),
                    allow_membership_overtime_deduction=True,
                    allow_staff_extension=True,
                    allow_manual_waiver_roles=["ADMIN"],
                    is_active=True,
                )
            )
            created_sports.append(sport.name)

    created_devices = []
    if db.scalar(select(BiometricDevice).where(BiometricDevice.device_code == "DEV-VIRTUAL-SCANNER-01")) is None:
        db.add(
            BiometricDevice(
                device_code="DEV-VIRTUAL-SCANNER-01",
                name="Front Desk Mock Scanner 01",
                provider_name="mock",
                bridge_url=settings.BIOMETRIC_BRIDGE_URL,
                location_label="Main Reception Desk",
                status="ONLINE",
                is_active=True,
                firmware_version="mock-v1.0.0",
            )
        )
        created_devices.append("DEV-VIRTUAL-SCANNER-01")

    if db.scalar(select(NotificationSetting)) is None:
        db.add(
            NotificationSetting(
                sms_enabled=True,
                whatsapp_enabled=True,
                sms_provider="mock",
                whatsapp_provider="mock",
                expiry_reminder_days=5,
                low_balance_threshold_minutes=120,
            )
        )

    created_templates = []
    for event_type, channel, name, body in DEFAULT_NOTIFICATION_TEMPLATES:
        existing_tpl = db.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.event_type == event_type,
                NotificationTemplate.channel == channel,
            )
        )
        if existing_tpl is None:
            db.add(
                NotificationTemplate(
                    event_type=event_type,
                    channel=channel,
                    name=name,
                    body_template=body,
                    is_active=True,
                )
            )
            created_templates.append(f"{event_type}:{channel}")

    if db.scalar(select(SiteSetting)) is None:
        db.add(
            SiteSetting(
                website_title="The King Elite Arena",
                logo_url="/assets/king-elite-logo.png",
                hero_heading="PLAY MORE. PLAY BETTER.",
                hero_subheading="Experience Badminton and Pickleball at The King Elite Arena.",
                hero_image_urls=[],
                about_title="About The King Elite Arena",
                about_description=(
                    "The King Elite Arena is a dedicated Badminton and Pickleball club operating a flexible shared-court model "
                    "with front-desk managed check-ins, independent player timers, sport-specific memberships, and biometric verification."
                ),
                mission="Deliver a disciplined, transparent, high-energy indoor court experience for individual players and groups.",
                vision="Combine modern facility operations with seamless player check-in, fair billing, and elite indoor standards.",
                facility_highlights=[
                    {
                        "title": "Shared-Court Flexibility",
                        "description": "Arrive smoothly for individual or group sessions managed dynamically across sport capacity.",
                    },
                    {
                        "title": "Independent Player Timers",
                        "description": "Every player's clock begins at check-in and pauses cleanly on temporary exit.",
                    },
                    {
                        "title": "Biometric & Desk Verification",
                        "description": "Fast front-desk check-in and check-out supported by secure template verification.",
                    },
                ],
                why_choose_us=[
                    {
                        "title": "Badminton & Pickleball Focused",
                        "description": "Purpose-configured sports, pricing increments, and sport-isolated memberships.",
                    },
                    {
                        "title": "Group Booking Freedom",
                        "description": "Add multiple players in one booking with individual playing-hour allowances.",
                    },
                    {
                        "title": "Transparent Counter Billing",
                        "description": "Itemized invoices and verified Cash or UPI / GPay receipts at the reception desk.",
                    },
                ],
                business_name="The King Elite Arena",
            )
        )

    if db.scalar(select(FacilityInfo)) is None:
        badminton_row = db.scalar(select(Sport).where(Sport.slug == "badminton"))
        pickleball_row = db.scalar(select(Sport).where(Sport.slug == "pickleball"))
        if badminton_row is not None:
            db.add(
                FacilityInfo(
                    sport_id=badminton_row.id,
                    name="Badminton Arena",
                    sport_type="Badminton",
                    description="Indoor Badminton arena operated on a shared-court player allowance model.",
                    amenities=["Reception Check-In", "Biometric Entry", "Locker & Rest Zones"],
                    display_order=1,
                    is_visible=True,
                    is_active=True,
                )
            )
        if pickleball_row is not None:
            db.add(
                FacilityInfo(
                    sport_id=pickleball_row.id,
                    name="Pickleball Arena",
                    sport_type="Pickleball",
                    description="Dedicated Pickleball play area operated with individual player timers and sport capacity.",
                    amenities=["Reception Check-In", "Biometric Entry", "Player Lounge"],
                    display_order=2,
                    is_visible=True,
                    is_active=True,
                )
            )

    db.commit()
    return {
        "roles": list(roles_by_name.keys()),
        "created_users": created_users,
        "created_sports": created_sports,
        "created_devices": created_devices,
        "created_templates": created_templates,
    }


def main() -> None:
    with SessionLocal() as db:
        result = seed_database(db)
        print(f"Seed complete: {result}")


if __name__ == "__main__":
    main()
