from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.booking import Booking, BookingParticipant
from app.models.payment import Payment
from app.repositories.audit_repository import AuditRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.facility_repository import FacilityRepository
from app.repositories.membership_repository import MembershipRepository
from app.schemas.billing import PaymentCreate
from app.schemas.booking import (
    BookingCreate,
    BookingCustomerSummary,
    BookingParticipantAdd,
    BookingParticipantRead,
    BookingRead,
    BookingSportSummary,
    BookingUpdate,
)
from app.services.billing_service import BillingService
from app.services.facility_service import FacilityPricingService


class BookingService:
    """Shared-facility individual and group booking orchestration (no court_id assignment)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.bookings = BookingRepository(db)
        self.customers = CustomerRepository(db)
        self.facility = FacilityRepository(db)
        self.pricing = FacilityPricingService(db)
        self.audit = AuditRepository(db)

    def _to_booking_read(self, booking: Booking) -> BookingRead:
        total_player_hours = (Decimal(booking.total_allocated_minutes) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        pending_upi_amount = sum(
            (
                p.amount
                for p in self.db.scalars(
                    select(Payment).where(
                        Payment.booking_id == booking.id,
                        Payment.payment_status == "PENDING",
                        Payment.playing_session_id.is_(None),
                    )
                ).all()
            ),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        participants = [
            BookingParticipantRead(
                id=p.id,
                customer_id=p.customer_id,
                customer_code=p.customer.customer_code,
                customer_name=p.customer.full_name,
                mobile_number=p.customer.mobile_number,
                allocated_minutes=p.allocated_minutes,
                consumed_minutes=p.consumed_minutes,
                unit_price=p.unit_price,
                paid_amount=p.paid_amount,
                balance_due=max(Decimal("0.00"), (p.unit_price - p.paid_amount).quantize(Decimal("0.01"))),
                payment_status=p.payment_status,
                participant_status=p.participant_status,
                expected_arrival_at=p.expected_arrival_at,
                notes=p.notes,
                created_at=p.created_at,
            )
            for p in sorted(booking.participants, key=lambda item: item.created_at)
        ]

        return BookingRead(
            id=booking.id,
            booking_reference=booking.booking_reference,
            primary_customer_id=booking.primary_customer_id,
            primary_customer=BookingCustomerSummary.model_validate(booking.primary_customer),
            sport_id=booking.sport_id,
            sport=BookingSportSummary.model_validate(booking.sport),
            booking_type=booking.booking_type,
            booking_date=booking.booking_date,
            valid_until=booking.valid_until,
            total_participants=booking.total_participants,
            total_allocated_minutes=booking.total_allocated_minutes,
            total_player_hours=total_player_hours,
            total_amount=booking.total_amount,
            paid_amount=booking.paid_amount,
            balance_due=max(
                Decimal("0.00"),
                (booking.total_amount - booking.paid_amount).quantize(Decimal("0.01")),
            ),
            pending_upi_amount=pending_upi_amount,
            payment_status=booking.payment_status,
            booking_status=booking.booking_status,
            admin_payment_exception=booking.admin_payment_exception,
            admin_payment_exception_reason=booking.admin_payment_exception_reason,
            notes=booking.notes,
            created_by=booking.created_by,
            created_by_name=booking.creator.full_name if booking.creator else None,
            created_at=booking.created_at,
            updated_at=booking.updated_at,
            participants=participants,
        )

    def _recalculate_booking_totals(self, booking: Booking) -> None:
        active_participants = [
            p for p in booking.participants if p.participant_status != "CANCELLED"
        ]
        booking.total_participants = len(active_participants)
        booking.total_allocated_minutes = sum(p.allocated_minutes for p in active_participants)
        booking.total_amount = sum(
            (p.unit_price for p in active_participants), Decimal("0.00")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        BillingService._refresh_participant_and_booking_totals(booking)

    def list_bookings(
        self,
        *,
        search: Optional[str] = None,
        sport_id: Optional[uuid.UUID] = None,
        booking_type: Optional[str] = None,
        booking_status: Optional[str] = None,
        payment_status: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[BookingRead]:
        records = self.bookings.list_bookings(
            search=search,
            sport_id=sport_id,
            booking_type=booking_type,
            booking_status=booking_status,
            payment_status=payment_status,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        return [self._to_booking_read(b) for b in records]

    def get_booking(self, booking_id: uuid.UUID) -> BookingRead:
        booking = self.bookings.get_by_id(booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        return self._to_booking_read(booking)

    def create_booking(
        self,
        *,
        payload: BookingCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BookingRead:
        """Atomically create a shared-facility booking and all participant allowances."""
        try:
            sport = self.facility.get_sport_by_id(payload.sport_id)
            if sport is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sport not found.")
            if not sport.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Sport '{sport.name}' is currently inactive.",
                )

            primary_customer = self.customers.get_by_id(payload.primary_customer_id)
            if primary_customer is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Primary customer not found.",
                )
            if primary_customer.status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Primary customer profile is not ACTIVE.",
                )

            if payload.booking_type == "INDIVIDUAL" and len(payload.participants) != 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="An INDIVIDUAL booking must contain exactly 1 participant.",
                )

            seen_customer_ids = set()
            participant_rows: List[BookingParticipant] = []
            total_minutes = 0
            total_amount = Decimal("0.00")

            for item in payload.participants:
                if item.customer_id in seen_customer_ids:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Duplicate customer found in booking participants.",
                    )
                seen_customer_ids.add(item.customer_id)

                participant_customer = self.customers.get_by_id(item.customer_id)
                if participant_customer is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Participant customer '{item.customer_id}' was not found.",
                    )
                if participant_customer.status != "ACTIVE":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Participant '{participant_customer.full_name}' is not ACTIVE.",
                    )

                unit_price = self.pricing.calculate_participant_price(
                    sport=sport,
                    allocated_minutes=item.allocated_minutes,
                    booking_date=payload.booking_date,
                )
                total_minutes += item.allocated_minutes
                total_amount += unit_price

                participant_rows.append(
                    BookingParticipant(
                        customer_id=participant_customer.id,
                        allocated_minutes=item.allocated_minutes,
                        consumed_minutes=0,
                        unit_price=unit_price,
                        participant_status="PENDING",
                        notes=item.notes.strip() if item.notes else None,
                    )
                )

            seq = self.bookings.next_sequence_for_year(payload.booking_date.year)
            booking_reference = f"BK-{payload.booking_date.year}-{seq:06d}"

            has_single_payment = payload.payment is not None
            has_part_payments = bool(payload.participant_payments)
            if has_single_payment and has_part_payments:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Provide either a booking-level payment or per-participant payments, not both.",
                )

            is_free_booking = total_amount <= Decimal("0.00")
            if is_free_booking and (has_single_payment or has_part_payments):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Zero-value payment confirmations cannot mark a booking as PAID. "
                        "Free bookings require an authorized Admin Exception and mandatory reason."
                    ),
                )

            if payload.admin_payment_exception:
                if actor.role.name != "ADMIN":
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Only ADMIN users can grant a payment exception at booking confirmation.",
                    )
                if not payload.admin_payment_exception_reason or len(payload.admin_payment_exception_reason.strip()) < 3:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Admin payment exception requires a mandatory reason (minimum 3 characters).",
                    )

            if is_free_booking and not (payload.covered_by_membership or payload.admin_payment_exception):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Free bookings (₹0.00) require an authorized Admin Exception and mandatory reason.",
                )

            if not (
                has_single_payment
                or has_part_payments
                or payload.covered_by_membership
                or payload.admin_payment_exception
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Booking confirmation requires payment collection (Cash or UPI/GPay), "
                        "active membership coverage, or an authorized Admin payment exception."
                    ),
                )

            booking = Booking(
                booking_reference=booking_reference,
                primary_customer_id=primary_customer.id,
                sport_id=sport.id,
                booking_type=payload.booking_type,
                booking_date=payload.booking_date,
                valid_until=payload.valid_until,
                total_participants=len(participant_rows),
                total_allocated_minutes=total_minutes,
                total_amount=total_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                paid_amount=Decimal("0.00"),
                payment_status="PENDING",
                booking_status="CONFIRMED",
                admin_payment_exception=bool(payload.admin_payment_exception),
                admin_payment_exception_reason=(
                    payload.admin_payment_exception_reason.strip()
                    if payload.admin_payment_exception and payload.admin_payment_exception_reason
                    else None
                ),
                admin_payment_exception_by=actor.id if payload.admin_payment_exception else None,
                notes=payload.notes.strip() if payload.notes else None,
                created_by=actor.id,
                participants=participant_rows,
            )
            self.db.add(booking)
            self.db.flush()

            billing = BillingService(self.db)
            created_paid_payments = []
            part_by_customer = {p.customer_id: p for p in booking.participants}

            if payload.covered_by_membership and not (has_single_payment or has_part_payments):
                mem_repo = MembershipRepository(self.db)
                for p in booking.participants:
                    active_mem = mem_repo.get_active_membership_for_customer_sport(p.customer_id, sport.id)
                    if active_mem is None:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                f"Participant customer '{p.customer_id}' has no active paid {sport.name} "
                                "membership. Collect Cash/UPI payment or use an Admin payment exception."
                            ),
                        )

            if payload.payment is not None:
                p_in = payload.payment
                if p_in.payment_method == "CASH" and not p_in.confirm_cash_collected:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Staff must confirm Cash collection before completing booking.",
                    )
                target_part_id = booking.participants[0].id if booking.booking_type == "INDIVIDUAL" else None
                pay_read = billing.create_payment(
                    payload=PaymentCreate(
                        customer_id=p_in.customer_id or primary_customer.id,
                        booking_id=booking.id,
                        booking_participant_id=target_part_id,
                        transaction_type="BOOKING_PAYMENT",
                        amount=p_in.amount,
                        payment_method=p_in.payment_method,
                        upi_transaction_ref=p_in.upi_transaction_ref,
                        verify_now=p_in.verify_now,
                        confirm_upi_received=p_in.confirm_upi_received,
                        idempotency_key=p_in.idempotency_key,
                        notes=p_in.notes or f"Collected during booking creation ({booking_reference})",
                    ),
                    actor=actor,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    commit=False,
                )
                if pay_read.payment_status == "PAID":
                    created_paid_payments.append(pay_read)

            if payload.participant_payments:
                for p_item in payload.participant_payments:
                    part = part_by_customer.get(p_item.customer_id)
                    if part is None:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Payment customer '{p_item.customer_id}' is not a participant of this booking.",
                        )
                    if p_item.payment_method == "CASH" and not p_item.confirm_cash_collected:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Staff must confirm Cash collection before completing booking.",
                        )
                    pay_read = billing.create_payment(
                        payload=PaymentCreate(
                            customer_id=p_item.customer_id,
                            booking_id=booking.id,
                            booking_participant_id=part.id,
                            transaction_type="BOOKING_PAYMENT",
                            amount=p_item.amount,
                            payment_method=p_item.payment_method,
                            upi_transaction_ref=p_item.upi_transaction_ref,
                            verify_now=p_item.verify_now,
                            confirm_upi_received=p_item.confirm_upi_received,
                            idempotency_key=p_item.idempotency_key,
                            notes=p_item.notes or f"Participant payment at booking ({booking_reference})",
                        ),
                        actor=actor,
                        ip_address=ip_address,
                        user_agent=user_agent,
                        commit=False,
                    )
                    if pay_read.payment_status == "PAID":
                        created_paid_payments.append(pay_read)

            self.audit.create(
                action="BOOKING_CREATED",
                resource_type="booking",
                resource_id=str(booking.id),
                actor_user_id=actor.id,
                actor_role=actor.role.name,
                ip_address=ip_address,
                user_agent=user_agent,
                details={
                    "booking_reference": booking.booking_reference,
                    "booking_type": booking.booking_type,
                    "sport": sport.name,
                    "total_participants": booking.total_participants,
                    "total_allocated_minutes": booking.total_allocated_minutes,
                    "total_amount": str(booking.total_amount),
                    "paid_amount": str(booking.paid_amount),
                    "payment_status": booking.payment_status,
                    "is_free_booking": is_free_booking,
                    "admin_payment_exception": booking.admin_payment_exception,
                    "admin_payment_exception_reason": booking.admin_payment_exception_reason,
                },
            )
            self.db.commit()
            loaded = self.bookings.get_by_id(booking.id)
            result = self._to_booking_read(loaded or booking)
            try:
                from app.services.notification_service import NotificationService

                hrs = booking.total_allocated_minutes // 60
                mins = booking.total_allocated_minutes % 60
                dur = f"{hrs}h {mins}m" if mins else f"{hrs}h"
                notif = NotificationService(self.db)
                notif.dispatch_event_channels(
                    event_type="BOOKING_CONFIRMATION",
                    customer_id=primary_customer.id,
                    recipient_phone=primary_customer.mobile_number,
                    variables={
                        "customer_name": primary_customer.full_name,
                        "booking_reference": booking.booking_reference,
                        "booking_date": booking.booking_date.isoformat(),
                        "sport_name": sport.name,
                        "duration_display": dur,
                    },
                    idempotency_prefix=f"booking_confirm:{booking.id}",
                    booking_id=booking.id,
                )
                for p_paid in created_paid_payments:
                    notif.dispatch_event_channels(
                        event_type="PAYMENT_CONFIRMATION",
                        customer_id=p_paid.customer_id,
                        recipient_phone=p_paid.mobile_number,
                        variables={
                            "customer_name": p_paid.customer_name,
                            "payment_amount": str(p_paid.amount),
                            "payment_method": p_paid.payment_method,
                            "receipt_number": p_paid.receipt_number,
                        },
                        idempotency_prefix=f"payment_confirm:{p_paid.id}",
                        payment_id=p_paid.id,
                        booking_id=booking.id,
                    )
            except Exception:
                pass
            return result
        except Exception:
            self.db.rollback()
            raise

    def update_booking(
        self,
        *,
        booking_id: uuid.UUID,
        payload: BookingUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BookingRead:
        booking = self.bookings.get_by_id(booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking.booking_status in ("CANCELLED", "COMPLETED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot modify a booking that is {booking.booking_status}.",
            )

        if payload.booking_date is not None:
            booking.booking_date = payload.booking_date
        if payload.valid_until is not None:
            booking.valid_until = payload.valid_until
        if payload.notes is not None:
            booking.notes = payload.notes.strip() if payload.notes else None

        if payload.participant_updates:
            by_id = {p.id: p for p in booking.participants}
            for item in payload.participant_updates:
                participant = by_id.get(item.participant_id)
                if participant is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Participant '{item.participant_id}' not found on this booking.",
                    )
                if participant.participant_status != "PENDING":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Cannot modify duration after participant '{participant.customer.full_name}' has started.",
                    )
                participant.allocated_minutes = item.allocated_minutes
                participant.unit_price = self.pricing.calculate_participant_price(
                    sport=booking.sport,
                    allocated_minutes=item.allocated_minutes,
                    booking_date=booking.booking_date,
                )
                if item.notes is not None:
                    participant.notes = item.notes.strip() if item.notes else None

        self._recalculate_booking_totals(booking)
        self.audit.create(
            action="BOOKING_UPDATED",
            resource_type="booking",
            resource_id=str(booking.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"booking_reference": booking.booking_reference, "total_amount": str(booking.total_amount)},
        )
        self.db.commit()
        refreshed = self.bookings.get_by_id(booking.id)
        return self._to_booking_read(refreshed or booking)

    def add_participant(
        self,
        *,
        booking_id: uuid.UUID,
        payload: BookingParticipantAdd,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BookingRead:
        booking = self.bookings.get_by_id(booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking.booking_status in ("CANCELLED", "COMPLETED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot add participants to a {booking.booking_status} booking.",
            )

        customer = self.customers.get_by_id(payload.customer_id)
        if customer is None or customer.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Participant customer does not exist or is not ACTIVE.",
            )

        if any(p.customer_id == customer.id for p in booking.participants):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Customer '{customer.full_name}' is already in this booking.",
            )

        unit_price = self.pricing.calculate_participant_price(
            sport=booking.sport,
            allocated_minutes=payload.allocated_minutes,
            booking_date=booking.booking_date,
        )
        participant = BookingParticipant(
            booking_id=booking.id,
            customer_id=customer.id,
            allocated_minutes=payload.allocated_minutes,
            consumed_minutes=0,
            unit_price=unit_price,
            paid_amount=Decimal("0.00"),
            payment_status="PENDING",
            participant_status="PENDING",
            notes=payload.notes.strip() if payload.notes else None,
        )
        booking.participants.append(participant)
        if len(booking.participants) > 1:
            booking.booking_type = "GROUP"
        self._recalculate_booking_totals(booking)

        self.audit.create(
            action="BOOKING_PARTICIPANT_ADDED",
            resource_type="booking",
            resource_id=str(booking.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "booking_reference": booking.booking_reference,
                "customer_id": str(customer.id),
                "allocated_minutes": payload.allocated_minutes,
            },
        )
        self.db.commit()
        refreshed = self.bookings.get_by_id(booking.id)
        return self._to_booking_read(refreshed or booking)

    def remove_participant(
        self,
        *,
        booking_id: uuid.UUID,
        participant_id: uuid.UUID,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BookingRead:
        booking = self.bookings.get_by_id(booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking.booking_status in ("CANCELLED", "COMPLETED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot modify a {booking.booking_status} booking.",
            )

        target = next((p for p in booking.participants if p.id == participant_id), None)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Booking participant not found.",
            )
        if target.participant_status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove a participant after their session has started.",
            )
        active_remaining = [
            p for p in booking.participants if p.id != participant_id and p.participant_status != "CANCELLED"
        ]
        if not active_remaining:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the only participant. Cancel the booking instead.",
            )

        removed_customer_id = str(target.customer_id)
        booking.participants.remove(target)
        self.db.delete(target)
        self._recalculate_booking_totals(booking)

        self.audit.create(
            action="BOOKING_PARTICIPANT_REMOVED",
            resource_type="booking",
            resource_id=str(booking.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "booking_reference": booking.booking_reference,
                "removed_customer_id": removed_customer_id,
            },
        )
        self.db.commit()
        refreshed = self.bookings.get_by_id(booking.id)
        return self._to_booking_read(refreshed or booking)

    def cancel_booking(
        self,
        *,
        booking_id: uuid.UUID,
        reason: Optional[str],
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> BookingRead:
        booking = self.bookings.get_by_id(booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking.booking_status == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Booking is already cancelled.",
            )
        if booking.booking_status == "COMPLETED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Completed bookings cannot be cancelled.",
            )
        if any(p.participant_status == "CHECKED_IN" for p in booking.participants):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot cancel a booking while a participant is actively checked in.",
            )

        booking.booking_status = "CANCELLED"
        if booking.payment_status == "PENDING":
            booking.payment_status = "CANCELLED"
        for participant in booking.participants:
            if participant.participant_status == "PENDING":
                participant.participant_status = "CANCELLED"
        if reason:
            cancel_note = f"Cancelled: {reason.strip()}"
            booking.notes = f"{booking.notes}\n{cancel_note}".strip() if booking.notes else cancel_note

        self.audit.create(
            action="BOOKING_CANCELLED",
            resource_type="booking",
            resource_id=str(booking.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"booking_reference": booking.booking_reference, "reason": reason},
        )
        self.db.commit()
        refreshed = self.bookings.get_by_id(booking.id)
        result = self._to_booking_read(refreshed or booking)
        try:
            from app.services.notification_service import NotificationService

            NotificationService(self.db).dispatch_event_channels(
                event_type="BOOKING_CANCELLATION",
                customer_id=booking.primary_customer_id,
                recipient_phone=booking.primary_customer.mobile_number,
                variables={
                    "customer_name": booking.primary_customer.full_name,
                    "booking_reference": booking.booking_reference,
                    "booking_date": booking.booking_date.isoformat(),
                    "sport_name": booking.sport.name,
                },
                idempotency_prefix=f"booking_cancel:{booking.id}",
                booking_id=booking.id,
            )
        except Exception:
            pass
        return result
