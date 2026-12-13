from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.duration import format_seconds_display
from app.core.security import (
    decrypt_aadhaar,
    encrypt_aadhaar,
    mask_aadhaar_last4,
    normalize_aadhaar_digits,
)
from app.models.auth import User
from app.models.booking import Booking, BookingParticipant
from app.models.customer import Biometric, Customer
from app.models.facility import Sport
from app.models.membership import CustomerMembership
from app.models.payment import Payment
from app.models.session import AttendanceEvent, PlayingSession, SessionCharge
from app.models.system import Notification as NotificationModel
from app.repositories.audit_repository import AuditRepository
from app.repositories.customer_repository import CustomerRepository
from app.schemas.customer import (
    CustomerAadhaarAccessRead,
    CustomerBookingSummaryItem,
    CustomerCreate,
    CustomerHistoryResponse,
    CustomerMembershipSummaryItem,
    CustomerMergeRequest,
    CustomerPaymentSummaryItem,
    CustomerRead,
    CustomerUpdate,
)

DEFAULT_AADHAAR_PURPOSE = (
    "Optional club membership KYC & identity reference only (never used for biometric matching or UIDAI checks)."
)


def apply_optional_aadhaar_to_customer(
    customer: Customer,
    *,
    aadhaar_number: Optional[str],
    aadhaar_consent: bool,
    aadhaar_purpose: Optional[str] = None,
    clear_aadhaar: bool = False,
    now_utc: Optional[datetime] = None,
) -> Optional[dict]:
    """Validate, consent-check, and encrypt optional Aadhaar at rest without logging full digits."""
    ts = now_utc or datetime.now(timezone.utc)
    if clear_aadhaar:
        if not customer.has_aadhaar:
            return None
        prev_masked = customer.aadhaar_masked
        customer.aadhaar_encrypted = None
        customer.aadhaar_last4 = None
        customer.aadhaar_consent_given = False
        customer.aadhaar_consent_at = None
        customer.aadhaar_purpose = None
        return {"aadhaar_action": "CLEARED", "previous_masked": prev_masked}

    cleaned_raw = (aadhaar_number or "").strip()
    if not cleaned_raw:
        return None

    try:
        digits = normalize_aadhaar_digits(cleaned_raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if not aadhaar_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit customer consent is required before storing optional Aadhaar details.",
        )

    last4 = digits[-4:]
    purpose_text = (aadhaar_purpose or "").strip() or DEFAULT_AADHAAR_PURPOSE
    customer.aadhaar_encrypted = encrypt_aadhaar(digits)
    customer.aadhaar_last4 = last4
    customer.aadhaar_consent_given = True
    customer.aadhaar_consent_at = ts
    customer.aadhaar_purpose = purpose_text
    return {
        "aadhaar_action": "STORED",
        "aadhaar_masked": mask_aadhaar_last4(last4),
        "consent_given": True,
    }


def normalize_mobile_number(raw: str) -> str:
    """Normalize mobile number by stripping formatting while preserving optional leading '+'."""
    cleaned = re.sub(r"[\s\-().]", "", raw.strip())
    if cleaned.startswith("+"):
        digits = cleaned[1:]
        if not digits.isdigit() or not (7 <= len(digits) <= 15):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mobile number must contain 7 to 15 digits.",
            )
        return f"+{digits}"
    if not cleaned.isdigit() or not (7 <= len(cleaned) <= 15):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mobile number must contain 7 to 15 digits.",
        )
    return cleaned


class CustomerService:
    """Customer profile management, duplicate mobile prevention, and booking/payment history."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CustomerRepository(db)
        self.audit = AuditRepository(db)

    def list_customers(
        self,
        *,
        search: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Customer]:
        return self.repo.list_customers(
            search=search,
            status=status_filter,
            limit=limit,
            offset=offset,
        )

    def get_customer(self, customer_id: uuid.UUID) -> Customer:
        customer = self.repo.get_by_id(customer_id)
        if customer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found.",
            )
        return customer

    def create_customer(
        self,
        *,
        payload: CustomerCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[Customer, bool]:
        """Create a customer or return existing profile on duplicate mobile if reuse_existing=True."""
        normalized_mobile = normalize_mobile_number(payload.mobile_number)
        existing = self.repo.get_by_mobile(normalized_mobile)

        if existing is not None:
            if payload.reuse_existing:
                self.audit.create(
                    action="CUSTOMER_DUPLICATE_REUSED",
                    resource_type="customer",
                    resource_id=str(existing.id),
                    actor_user_id=actor.id,
                    actor_role=actor.role.name,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    details={"mobile_number": normalized_mobile, "customer_code": existing.customer_code},
                )
                self.db.commit()
                return existing, True

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "DUPLICATE_MOBILE",
                    "message": f"A customer profile already exists for mobile number {normalized_mobile}.",
                    "existing_customer": CustomerRead.model_validate(existing).model_dump(mode="json"),
                },
            )

        customer = Customer(
            customer_code=self.repo.next_customer_code(),
            full_name=payload.full_name.strip(),
            mobile_number=normalized_mobile,
            email=str(payload.email).lower().strip() if payload.email else None,
            notes=payload.notes.strip() if payload.notes else None,
            status="ACTIVE",
            created_by=actor.id,
        )
        aadhaar_audit = apply_optional_aadhaar_to_customer(
            customer,
            aadhaar_number=payload.aadhaar_number,
            aadhaar_consent=payload.aadhaar_consent,
            aadhaar_purpose=payload.aadhaar_purpose,
        )
        self.db.add(customer)
        self.db.flush()

        self.audit.create(
            action="CUSTOMER_CREATED",
            resource_type="customer",
            resource_id=str(customer.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "customer_code": customer.customer_code,
                "mobile_number": customer.mobile_number,
                "full_name": customer.full_name,
                **(aadhaar_audit or {}),
            },
        )
        self.db.commit()
        self.db.refresh(customer)
        return customer, False

    def update_customer(
        self,
        *,
        customer_id: uuid.UUID,
        payload: CustomerUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Customer:
        customer = self.get_customer(customer_id)
        changes = {}

        if payload.mobile_number is not None:
            normalized_mobile = normalize_mobile_number(payload.mobile_number)
            if normalized_mobile != customer.mobile_number:
                duplicate = self.repo.get_by_mobile(normalized_mobile)
                if duplicate is not None and duplicate.id != customer.id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail={
                            "code": "DUPLICATE_MOBILE",
                            "message": f"Mobile number {normalized_mobile} is already registered to {duplicate.full_name}.",
                            "existing_customer": CustomerRead.model_validate(duplicate).model_dump(mode="json"),
                        },
                    )
                customer.mobile_number = normalized_mobile
                changes["mobile_number"] = normalized_mobile

        if payload.full_name is not None:
            customer.full_name = payload.full_name.strip()
            changes["full_name"] = customer.full_name
        if payload.email is not None:
            customer.email = str(payload.email).lower().strip() if payload.email else None
            changes["email"] = customer.email
        if payload.status is not None:
            customer.status = payload.status
            changes["status"] = customer.status
        if payload.notes is not None:
            customer.notes = payload.notes.strip() if payload.notes else None
            changes["notes"] = customer.notes

        aadhaar_audit = apply_optional_aadhaar_to_customer(
            customer,
            aadhaar_number=payload.aadhaar_number,
            aadhaar_consent=payload.aadhaar_consent,
            aadhaar_purpose=payload.aadhaar_purpose,
            clear_aadhaar=payload.clear_aadhaar,
        )
        if aadhaar_audit:
            changes.update(aadhaar_audit)

        self.audit.create(
            action="CUSTOMER_UPDATED",
            resource_type="customer",
            resource_id=str(customer.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def merge_customers(
        self,
        *,
        payload: CustomerMergeRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Customer:
        """Controlled merge of duplicate customer into target customer inside an atomic transaction."""
        if payload.source_customer_id == payload.target_customer_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source and target customers must be different.",
            )

        source = self.get_customer(payload.source_customer_id)
        target = self.get_customer(payload.target_customer_id)

        if target.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target customer profile must be ACTIVE.",
            )

        # Reassign primary bookings
        for booking in self.db.scalars(
            select(Booking).where(Booking.primary_customer_id == source.id)
        ).all():
            booking.primary_customer_id = target.id

        # Reassign participant rows safely (avoid uq_booking_participant_customer collision)
        for participant in self.db.scalars(
            select(BookingParticipant).where(BookingParticipant.customer_id == source.id)
        ).all():
            existing_target_part = self.db.scalar(
                select(BookingParticipant).where(
                    BookingParticipant.booking_id == participant.booking_id,
                    BookingParticipant.customer_id == target.id,
                )
            )
            if existing_target_part is None:
                participant.customer_id = target.id
            else:
                existing_target_part.allocated_minutes += participant.allocated_minutes
                existing_target_part.unit_price += participant.unit_price
                self.db.delete(participant)

        for model_cls in (
            CustomerMembership,
            Payment,
            Biometric,
            PlayingSession,
            AttendanceEvent,
            SessionCharge,
            NotificationModel,
        ):
            for record in self.db.scalars(
                select(model_cls).where(model_cls.customer_id == source.id)
            ).all():
                record.customer_id = target.id

        source.status = "INACTIVE"
        source.merged_into_customer_id = target.id
        if source.has_aadhaar and not target.has_aadhaar:
            target.aadhaar_encrypted = source.aadhaar_encrypted
            target.aadhaar_last4 = source.aadhaar_last4
            target.aadhaar_consent_given = source.aadhaar_consent_given
            target.aadhaar_consent_at = source.aadhaar_consent_at
            target.aadhaar_purpose = source.aadhaar_purpose
        source.aadhaar_encrypted = None
        source.aadhaar_last4 = None
        source.aadhaar_consent_given = False
        source.aadhaar_consent_at = None
        source.aadhaar_purpose = None
        merge_note = f"Merged into {target.customer_code} ({target.id}): {payload.reason.strip()}"
        source.notes = f"{source.notes}\n{merge_note}".strip() if source.notes else merge_note

        self.audit.create(
            action="CUSTOMER_MERGED",
            resource_type="customer",
            resource_id=str(target.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "source_customer_id": str(source.id),
                "source_customer_code": source.customer_code,
                "target_customer_id": str(target.id),
                "target_customer_code": target.customer_code,
                "reason": payload.reason.strip(),
            },
        )
        self.db.commit()
        self.db.refresh(target)
        return target

    def get_customer_aadhaar(
        self,
        *,
        customer_id: uuid.UUID,
        reveal: bool,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> CustomerAadhaarAccessRead:
        """Restricted Admin-only Aadhaar inspection (audited without ever logging raw Aadhaar digits)."""
        if actor.role.name != "ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized ADMIN users can inspect restricted Aadhaar details.",
            )
        customer = self.get_customer(customer_id)
        revealed_digits: Optional[str] = None
        if reveal and customer.has_aadhaar and customer.aadhaar_encrypted:
            revealed_digits = decrypt_aadhaar(customer.aadhaar_encrypted)

        self.audit.create(
            action="CUSTOMER_AADHAAR_ACCESSED",
            resource_type="customer",
            resource_id=str(customer.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "customer_code": customer.customer_code,
                "aadhaar_masked": customer.aadhaar_masked,
                "revealed": bool(reveal and revealed_digits),
            },
        )
        self.db.commit()
        return CustomerAadhaarAccessRead(
            customer_id=customer.id,
            customer_code=customer.customer_code,
            full_name=customer.full_name,
            has_aadhaar=customer.has_aadhaar,
            aadhaar_masked=customer.aadhaar_masked,
            aadhaar_consent_given=customer.aadhaar_consent_given,
            aadhaar_consent_at=customer.aadhaar_consent_at,
            aadhaar_purpose=customer.aadhaar_purpose,
            aadhaar_number=revealed_digits,
        )

    def delete_customer_aadhaar(
        self,
        *,
        customer_id: uuid.UUID,
        actor: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Customer:
        """Delete optional Aadhaar data for a customer and record an immutable audit entry."""
        customer = self.get_customer(customer_id)
        aadhaar_audit = apply_optional_aadhaar_to_customer(
            customer,
            aadhaar_number=None,
            aadhaar_consent=False,
            clear_aadhaar=True,
        )
        self.audit.create(
            action="CUSTOMER_AADHAAR_DELETED",
            resource_type="customer",
            resource_id=str(customer.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "customer_code": customer.customer_code,
                "reason": reason.strip() if reason else "Customer/Staff requested removal",
                **(aadhaar_audit or {"aadhaar_action": "NONE_STORED"}),
            },
        )
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def get_customer_history(self, customer_id: uuid.UUID) -> CustomerHistoryResponse:
        customer = self.get_customer(customer_id)
        bookings = self.repo.get_customer_bookings(customer.id)

        sports_map = {
            sport.id: sport.name for sport in self.db.scalars(select(Sport)).all()
        }

        booking_ids = [b.id for b in bookings]
        participants_by_booking: dict[uuid.UUID, BookingParticipant] = {}
        if booking_ids:
            own_parts = self.db.scalars(
                select(BookingParticipant).where(
                    BookingParticipant.booking_id.in_(booking_ids),
                    BookingParticipant.customer_id == customer.id,
                )
            ).all()
            participants_by_booking = {p.booking_id: p for p in own_parts}

        individual_bookings: List[CustomerBookingSummaryItem] = []
        group_bookings: List[CustomerBookingSummaryItem] = []
        total_allocated_minutes = 0

        for booking in bookings:
            own_part = participants_by_booking.get(booking.id)
            allocated = own_part.allocated_minutes if own_part else 0
            total_allocated_minutes += allocated

            item = CustomerBookingSummaryItem(
                booking_id=booking.id,
                booking_reference=booking.booking_reference,
                sport_name=sports_map.get(booking.sport_id, "Unknown"),
                booking_type=booking.booking_type,
                booking_date=booking.booking_date,
                booking_status=booking.booking_status,
                payment_status=booking.payment_status,
                total_participants=booking.total_participants,
                participant_allocated_minutes=allocated,
                participant_status=own_part.participant_status if own_part else "PRIMARY_CONTACT",
                total_amount=booking.total_amount,
                is_primary_customer=(booking.primary_customer_id == customer.id),
                created_at=booking.created_at,
            )
            if booking.booking_type == "GROUP":
                group_bookings.append(item)
            else:
                individual_bookings.append(item)

        payments = self.repo.get_customer_payments(customer.id)
        memberships = self.repo.get_customer_memberships(customer.id)
        total_paid = sum((p.amount for p in payments if p.payment_status == "PAID"), Decimal("0.00"))

        return CustomerHistoryResponse(
            customer=CustomerRead.model_validate(customer),
            individual_bookings=individual_bookings,
            group_bookings=group_bookings,
            payments=[
                CustomerPaymentSummaryItem(
                    id=p.id,
                    receipt_number=p.receipt_number,
                    amount=p.amount,
                    payment_method=p.payment_method,
                    payment_status=p.payment_status,
                    collected_at=p.collected_at,
                )
                for p in payments
            ],
            memberships=[
                CustomerMembershipSummaryItem(
                    id=m.id,
                    sport_id=m.sport_id,
                    sport_name=sports_map.get(m.sport_id, "Unknown"),
                    plan_name=m.plan_name_snapshot or (m.plan.name if m.plan else "Membership"),
                    total_minutes=m.total_minutes,
                    remaining_minutes=m.remaining_minutes,
                    total_seconds=m.total_seconds,
                    consumed_seconds=m.consumed_seconds,
                    remaining_seconds=m.remaining_seconds,
                    remaining_hours_display=format_seconds_display(m.remaining_seconds),
                    grace_total_seconds=m.grace_total_seconds or 0,
                    grace_consumed_seconds=m.grace_consumed_seconds or 0,
                    grace_remaining_seconds=m.grace_remaining_seconds or 0,
                    grace_remaining_hours_display=format_seconds_display(m.grace_remaining_seconds or 0),
                    total_remaining_seconds=m.remaining_seconds + (m.grace_remaining_seconds or 0),
                    total_remaining_hours_display=format_seconds_display(
                        m.remaining_seconds + (m.grace_remaining_seconds or 0)
                    ),
                    start_date=m.start_date,
                    expiry_date=m.expiry_date,
                    status=m.status,
                )
                for m in memberships
            ],
            total_allocated_minutes=total_allocated_minutes,
            total_paid_amount=total_paid,
        )
