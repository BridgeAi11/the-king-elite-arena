from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import List, Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.duration import format_seconds_display
from app.integrations.biometric.dev_adapter import BiometricDevTestProvider
from app.models.auth import User
from app.models.biometric import BiometricDevice
from app.models.booking import Booking, BookingParticipant
from app.models.customer import Customer
from app.models.facility import FacilityCapacity, Sport
from app.models.membership import CustomerMembership, MembershipTransaction
from app.models.payment import Payment
from app.models.session import AttendanceEvent, PlayingSession, SessionCharge
from app.repositories.audit_repository import AuditRepository
from app.repositories.facility_repository import FacilityRepository
from app.repositories.session_repository import SessionRepository
from app.services.billing_service import BillingService
from app.services.membership_service import MembershipService
from app.schemas.billing import PaymentCreate
from app.schemas.session import (
    ActiveSessionsResponse,
    AttendanceEventRead,
    CapacityOverrideRequest,
    CheckInRequest,
    CheckOutRequest,
    CheckoutPaymentInput,
    FacilityCapacityUpdate,
    FacilityOccupancyDashboardRead,
    ManualCorrectionRequest,
    SessionActionRequest,
    SessionRead,
    SportOccupancyRead,
)

IST_TZ = ZoneInfo("Asia/Kolkata")


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_ist_iso(dt: Optional[datetime]) -> Optional[str]:
    utc_dt = _as_utc(dt)
    if utc_dt is None:
        return None
    return utc_dt.astimezone(IST_TZ).isoformat()


class SessionService:
    """Authoritative server-timestamped playing sessions, attendance events, and shared capacity."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SessionRepository(db)
        self.facility_repo = FacilityRepository(db)
        self.audit = AuditRepository(db)
        self.biometric_adapter = BiometricDevTestProvider()

    def _get_linked_membership(self, session: PlayingSession) -> Optional[CustomerMembership]:
        if session.customer_membership_id is None:
            return None
        return self.db.get(CustomerMembership, session.customer_membership_id)

    def _compute_timers(self, session: PlayingSession, now_utc: datetime) -> tuple[int, int, int]:
        """Return (elapsed_seconds, remaining_seconds, overtime_seconds) from server timestamps."""
        base_seconds = session.accumulated_active_seconds or 0
        if session.session_status in ("ACTIVE", "OVERTIME") and session.last_resumed_at is not None:
            resumed_at = _as_utc(session.last_resumed_at)
            delta = max(0, int((now_utc - resumed_at).total_seconds()))
            elapsed_seconds = base_seconds + delta
        else:
            elapsed_seconds = base_seconds

        # Open walk-in membership sessions track against live wallet balance rather than a fixed booking allocation
        if session.customer_membership_id is not None and session.booking_participant_id is None:
            if session.session_status in ("COMPLETED", "CANCELLED"):
                ot_secs = (session.overtime_minutes or 0) * 60
                return elapsed_seconds, 0, ot_secs
            ms = self._get_linked_membership(session)
            wallet_secs = (
                (ms.remaining_seconds + (ms.grace_remaining_seconds or 0))
                if ms is not None
                else 0
            )
            remaining_seconds = max(0, wallet_secs - elapsed_seconds)
            overtime_seconds = max(0, elapsed_seconds - wallet_secs)
            return elapsed_seconds, remaining_seconds, overtime_seconds

        if session.allowed_minutes > 0:
            allowed_seconds = session.allowed_minutes * 60
            remaining_seconds = max(0, allowed_seconds - elapsed_seconds)
            overtime_seconds = max(0, elapsed_seconds - allowed_seconds)
            return elapsed_seconds, remaining_seconds, overtime_seconds

        return elapsed_seconds, 0, 0

    def _compute_overtime_charge(
        self, *, sport: Sport, overtime_minutes: int, on_date
    ) -> Decimal:
        if overtime_minutes <= 0:
            return Decimal("0.00")
        rule = self.facility_repo.get_effective_pricing_rule(sport_id=sport.id, on_date=on_date)
        grace = rule.grace_period_minutes if rule else 10
        if overtime_minutes <= grace:
            return Decimal("0.00")

        unit = rule.overtime_billing_unit_minutes if rule else 30
        rate = (
            rule.overtime_rate_per_hour
            if rule and rule.overtime_rate_per_hour > 0
            else sport.overtime_rate_per_hour
        )
        penalty = rule.fixed_penalty_amount if rule else Decimal("0.00")
        billable_units = math.ceil(overtime_minutes / unit)
        billable_minutes = billable_units * unit
        amount = ((rate * Decimal(billable_minutes)) / Decimal(60)) + penalty
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def _sync_overtime_state(self, session: PlayingSession, now_utc: datetime) -> bool:
        """Transition ACTIVE -> OVERTIME if allocated duration is exceeded (never auto-completes)."""
        if session.session_status not in ("ACTIVE", "OVERTIME"):
            return False
        elapsed_seconds, _, overtime_seconds = self._compute_timers(session, now_utc)
        session.consumed_minutes = elapsed_seconds // 60
        if overtime_seconds > 0:
            overtime_mins = math.ceil(overtime_seconds / 60)
            changed = (
                session.session_status != "OVERTIME"
                or session.overtime_minutes != overtime_mins
            )
            session.session_status = "OVERTIME"
            session.overtime_minutes = overtime_mins
            if session.sport:
                session.additional_charge = self._compute_overtime_charge(
                    sport=session.sport,
                    overtime_minutes=overtime_mins,
                    on_date=now_utc.astimezone(IST_TZ).date(),
                )
            return changed
        return False

    def _to_session_read(self, session: PlayingSession, now_utc: datetime) -> SessionRead:
        elapsed_seconds, remaining_seconds, overtime_seconds = self._compute_timers(session, now_utc)
        if session.session_status in ("ACTIVE", "OVERTIME") and overtime_seconds > 0 and session.sport:
            live_overtime_mins = math.ceil(overtime_seconds / 60)
            effective_additional_charge = self._compute_overtime_charge(
                sport=session.sport,
                overtime_minutes=live_overtime_mins,
                on_date=now_utc.astimezone(IST_TZ).date(),
            )
        else:
            effective_additional_charge = session.additional_charge or Decimal("0.00")

        session_payments = list(
            self.db.scalars(
                select(Payment).where(Payment.playing_session_id == session.id)
            ).all()
        )
        additional_paid = sum(
            (p.amount for p in session_payments if p.payment_status == "PAID"),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        has_pending_session_upi = any(p.payment_status == "PENDING" for p in session_payments)
        additional_due = max(
            Decimal("0.00"),
            (effective_additional_charge - additional_paid).quantize(Decimal("0.01")),
        )
        if effective_additional_charge <= Decimal("0.00"):
            additional_pay_status = "NONE"
        elif additional_due == Decimal("0.00"):
            additional_pay_status = "PAID"
        elif additional_paid > Decimal("0.00"):
            additional_pay_status = "PARTIALLY_PAID"
        elif has_pending_session_upi:
            additional_pay_status = "PENDING"
        else:
            additional_pay_status = "PENDING"

        ms = self._get_linked_membership(session)
        is_membership_session = session.customer_membership_id is not None
        if is_membership_session and session.booking_participant_id is None:
            session_mode = "MEMBERSHIP_OPEN"
        elif is_membership_session:
            session_mode = "BOOKED_MEMBERSHIP"
        else:
            session_mode = "BOOKING"

        membership_plan_name: Optional[str] = None
        membership_remaining_seconds: Optional[int] = None
        membership_remaining_display: Optional[str] = None
        membership_deducted_seconds: Optional[int] = None
        membership_actual_deducted_seconds: Optional[int] = None
        membership_grace_deducted_seconds: Optional[int] = None
        if ms is not None:
            membership_plan_name = ms.plan_name_snapshot or (ms.plan.name if ms.plan else "Membership")
            wallet_total_rem = ms.remaining_seconds + (ms.grace_remaining_seconds or 0)
            if session.session_status in ("COMPLETED", "CANCELLED"):
                membership_remaining_seconds = wallet_total_rem
                txs = list(
                    self.db.scalars(
                        select(MembershipTransaction).where(
                            MembershipTransaction.customer_membership_id == ms.id,
                            MembershipTransaction.playing_session_id == session.id,
                            MembershipTransaction.transaction_type.in_(["DEDUCT_SESSION", "DEDUCT_GRACE"]),
                        )
                    ).all()
                )
                if txs:
                    actual_ded = sum(
                        abs(tx.actual_seconds_delta if tx.actual_seconds_delta != 0 else (tx.seconds_delta if tx.seconds_delta != 0 else tx.minutes_delta * 60))
                        for tx in txs
                        if tx.transaction_type == "DEDUCT_SESSION"
                    )
                    grace_ded = sum(
                        abs(tx.grace_seconds_delta if tx.grace_seconds_delta != 0 else tx.seconds_delta)
                        for tx in txs
                        if tx.transaction_type == "DEDUCT_GRACE"
                    )
                    membership_actual_deducted_seconds = actual_ded
                    membership_grace_deducted_seconds = grace_ded
                    membership_deducted_seconds = actual_ded + grace_ded
            else:
                membership_remaining_seconds = max(0, wallet_total_rem - elapsed_seconds)
            membership_remaining_display = format_seconds_display(membership_remaining_seconds)

        return SessionRead(
            id=session.id,
            session_code=session.session_code,
            customer_id=session.customer_id,
            customer_name=session.customer.full_name,
            customer_code=session.customer.customer_code,
            mobile_number=session.customer.mobile_number,
            booking_id=session.booking_id,
            booking_reference=session.booking.booking_reference if session.booking else None,
            booking_participant_id=session.booking_participant_id,
            customer_membership_id=session.customer_membership_id,
            is_membership_session=is_membership_session,
            session_mode=session_mode,
            membership_plan_name=membership_plan_name,
            membership_remaining_seconds=membership_remaining_seconds,
            membership_remaining_display=membership_remaining_display,
            membership_deducted_seconds=membership_deducted_seconds,
            membership_actual_deducted_seconds=membership_actual_deducted_seconds,
            membership_grace_deducted_seconds=membership_grace_deducted_seconds,
            sport_id=session.sport_id,
            sport_name=session.sport.name,
            check_in_at=_as_utc(session.check_in_at),
            check_in_at_ist=_to_ist_iso(session.check_in_at) or "",
            expected_end_at=_as_utc(session.expected_end_at),
            expected_end_at_ist=_to_ist_iso(session.expected_end_at) or "",
            check_out_at=_as_utc(session.check_out_at),
            check_out_at_ist=_to_ist_iso(session.check_out_at),
            paused_at=_as_utc(session.paused_at),
            last_resumed_at=_as_utc(session.last_resumed_at),
            total_paused_seconds=session.total_paused_seconds,
            accumulated_active_seconds=session.accumulated_active_seconds,
            allowed_minutes=0 if session_mode == "MEMBERSHIP_OPEN" else session.allowed_minutes,
            consumed_minutes=elapsed_seconds // 60 if session.session_status in ("ACTIVE", "OVERTIME") else session.consumed_minutes,
            overtime_minutes=math.ceil(overtime_seconds / 60) if overtime_seconds > 0 else session.overtime_minutes,
            elapsed_seconds=elapsed_seconds,
            remaining_seconds=remaining_seconds,
            overtime_seconds=overtime_seconds,
            server_time_utc=now_utc,
            additional_charge=effective_additional_charge,
            additional_charge_paid=additional_paid,
            additional_charge_due=additional_due,
            additional_payment_status=additional_pay_status,
            session_status=session.session_status,
            capacity_override_used=session.capacity_override_used,
            capacity_override_reason=session.capacity_override_reason,
            notes=session.notes,
            created_at=_as_utc(session.created_at),
            updated_at=_as_utc(session.updated_at),
        )

    def _to_attendance_read(self, event: AttendanceEvent) -> AttendanceEventRead:
        return AttendanceEventRead(
            id=event.id,
            playing_session_id=event.playing_session_id,
            session_code=event.session.session_code if event.session else None,
            customer_id=event.customer_id,
            customer_name=event.customer.full_name,
            customer_code=event.customer.customer_code,
            event_type=event.event_type,
            verification_mode=event.verification_mode,
            device_id=event.device_id,
            recorded_by=event.recorded_by,
            recorded_by_name=event.recorder.full_name if event.recorder else None,
            reason=event.reason,
            event_timestamp=_as_utc(event.event_timestamp),
            event_timestamp_ist=_to_ist_iso(event.event_timestamp) or "",
            metadata=event.metadata_json or {},
        )

    def _sync_parent_booking_status(self, booking_id: Optional[uuid.UUID]) -> None:
        if booking_id is None:
            return
        booking = self.db.get(Booking, booking_id)
        if booking is None or booking.booking_status == "CANCELLED":
            return
        participants = list(
            self.db.scalars(
                select(BookingParticipant).where(
                    BookingParticipant.booking_id == booking.id,
                    BookingParticipant.participant_status != "CANCELLED",
                )
            ).all()
        )
        if not participants:
            return
        statuses = {p.participant_status for p in participants}
        if statuses == {"COMPLETED"}:
            booking.booking_status = "COMPLETED"
        elif statuses == {"PENDING"}:
            booking.booking_status = "CONFIRMED"
        elif "PENDING" in statuses:
            booking.booking_status = "PARTIALLY_STARTED"
        else:
            booking.booking_status = "IN_PROGRESS"

    def _acquire_capacity_slot(
        self,
        *,
        sport: Sport,
        capacity_override: bool,
        override_reason: Optional[str],
        actor: User,
    ) -> FacilityCapacity:
        cap = self.repo.get_capacity_for_sport(sport.id, for_update=True)
        if cap is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Facility capacity is not configured for {sport.name}.",
            )

        if capacity_override:
            if actor.role.name != "ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only ADMIN users can approve a facility capacity override.",
                )
            if not cap.allow_admin_override:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Admin capacity override is disabled for {sport.name}.",
                )
            if not override_reason or len(override_reason.strip()) < 3:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A mandatory reason is required for facility capacity override.",
                )

        # Atomic conditional increment prevents race conditions on both PostgreSQL & SQLite
        stmt = (
            update(FacilityCapacity)
            .where(FacilityCapacity.sport_id == sport.id)
            .values(current_occupancy=FacilityCapacity.current_occupancy + 1)
        )
        if not capacity_override:
            stmt = stmt.where(FacilityCapacity.current_occupancy < FacilityCapacity.max_players)

        result = self.db.execute(stmt)
        if result.rowcount != 1:
            self.db.refresh(cap)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{sport.name} capacity reached ({cap.current_occupancy}/{cap.max_players} players inside). "
                    "Admin override with a mandatory reason is required to admit additional players."
                ),
            )
        self.db.flush()
        self.db.refresh(cap)
        return cap

    def _release_capacity_slot(self, sport_id: uuid.UUID) -> None:
        self.repo.get_capacity_for_sport(sport_id, for_update=True)
        stmt = (
            update(FacilityCapacity)
            .where(
                FacilityCapacity.sport_id == sport_id,
                FacilityCapacity.current_occupancy > 0,
            )
            .values(current_occupancy=FacilityCapacity.current_occupancy - 1)
        )
        self.db.execute(stmt)
        self.db.flush()

    def _validate_verification(
        self,
        *,
        verification_mode: str,
        manual_override: bool,
        reason: Optional[str],
        device_id: Optional[str],
        biometric_token: Optional[str],
        actor: User,
    ) -> tuple[str, bool, Optional[str]]:
        """Enforce biometric-first verification unless an authorized manual override with reason is supplied."""
        if actor.role.name not in ("ADMIN", "STAFF"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only authorized Staff or Admin can perform player check-in/check-out.",
            )

        effective_mode = (
            "MANUAL_STAFF" if (manual_override and verification_mode == "BIOMETRIC") else verification_mode
        )
        if effective_mode == "ADMIN_OVERRIDE" and actor.role.name != "ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only ADMIN users may perform ADMIN_OVERRIDE verification.",
            )

        is_manual = effective_mode in ("MANUAL_STAFF", "ADMIN_OVERRIDE") or manual_override
        if is_manual:
            cleaned_reason = (reason or "").strip()
            if len(cleaned_reason) < 3:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Manual verification override requires a mandatory reason "
                        "(minimum 3 characters, e.g., scanner disconnected or fingerprint mismatch)."
                    ),
                )
            return effective_mode, True, cleaned_reason

        cleaned_token = (biometric_token or "").strip()
        if not cleaned_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Biometric verification is required for standard check-in/check-out. "
                    "Provide a biometric scan or switch to Manual Override with a reason."
                ),
            )
        if device_id and device_id.strip():
            device = self.db.scalar(
                select(BiometricDevice).where(BiometricDevice.device_code == device_id.strip())
            )
            if device is not None and (
                not device.is_active
                or device.status in ("OFFLINE", "DISCONNECTED", "INACTIVE", "MAINTENANCE")
            ):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=(
                        f"Biometric scanner '{device.device_code}' is {device.status}. "
                        "Use Manual Staff Override with a mandatory reason."
                    ),
                )
        return "BIOMETRIC", False, None

    @staticmethod
    def _audit_verification_fields(
        *,
        verification_mode: str,
        manual_override_reason: Optional[str],
        biometric_id: Optional[uuid.UUID],
        actor: User,
    ) -> dict:
        """Build consistent BIOMETRIC vs MANUAL OVERRIDE metadata for audit and attendance trails."""
        is_manual = verification_mode in ("MANUAL_STAFF", "ADMIN_OVERRIDE")
        return {
            "verification_mode": verification_mode,
            "verification_method": "MANUAL" if is_manual else "BIOMETRIC",
            "manual_override": is_manual,
            "manual_override_label": "MANUAL OVERRIDE" if is_manual else None,
            "manual_override_reason": manual_override_reason if is_manual else None,
            "biometric_id": None if is_manual else (str(biometric_id) if biometric_id else None),
            "biometric_verification_result": None if is_manual else "MATCHED",
            "recorded_by_staff_id": str(actor.id),
        }

    def _resolve_customer_and_biometric(
        self,
        *,
        customer_id: Optional[uuid.UUID],
        booking_participant_id: Optional[uuid.UUID],
        biometric_token: Optional[str],
        is_manual: bool,
        device_id: Optional[str],
    ) -> tuple[Customer, Optional[BookingParticipant], Optional[uuid.UUID]]:
        participant: Optional[BookingParticipant] = None
        biometric_id: Optional[uuid.UUID] = None
        customer: Optional[Customer] = None

        if booking_participant_id is not None:
            participant = self.db.get(BookingParticipant, booking_participant_id)
            if participant is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Booking participant not found.",
                )
            customer = self.db.get(Customer, participant.customer_id)

        if not is_manual and biometric_token:
            verify_result = self.biometric_adapter.identify(
                device_id=device_id,
                simulated_template_ref=biometric_token,
            )
            if not verify_result.matched:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=verify_result.error_message or "Biometric verification failed.",
                )
            match = self.repo.find_customer_by_biometric_token(biometric_token)
            if match is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No active enrolled customer matches this biometric fingerprint/token.",
                )
            resolved_cust, bio = match
            if customer is not None and resolved_cust.id != customer.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Biometric scan does not match the selected booking participant.",
                )
            if customer_id is not None and resolved_cust.id != customer_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Biometric scan does not match the specified customer.",
                )
            customer = resolved_cust
            biometric_id = bio.id if bio else None
        elif customer_id is not None:
            found = self.db.get(Customer, customer_id)
            if found is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
            if customer is not None and found.id != customer.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Customer ID does not match the selected booking participant.",
                )
            customer = found

        if customer is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide customer_id, booking_participant_id, or biometric_token.",
            )
        if customer.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Customer '{customer.full_name}' is not ACTIVE.",
            )
        return customer, participant, biometric_id

    def check_in(
        self,
        *,
        payload: CheckInRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        """Verify eligibility, enforce capacity atomically, and start or resume an independent session."""
        now_utc = datetime.now(timezone.utc)
        try:
            manual_reason_candidate = (
                payload.manual_override_reason
                or payload.notes
                or (payload.capacity_override_reason if payload.verification_mode == "ADMIN_OVERRIDE" else None)
            )
            effective_mode, is_manual, override_reason = self._validate_verification(
                verification_mode=payload.verification_mode,
                manual_override=payload.manual_override,
                reason=manual_reason_candidate,
                device_id=payload.device_id,
                biometric_token=payload.biometric_token,
                actor=actor,
            )
            customer, participant, biometric_id = self._resolve_customer_and_biometric(
                customer_id=payload.customer_id,
                booking_participant_id=payload.booking_participant_id,
                biometric_token=payload.biometric_token,
                is_manual=is_manual,
                device_id=payload.device_id,
            )

            open_session = self.repo.get_open_session_for_customer(customer.id, for_update=True)
            if open_session is not None:
                if open_session.session_status == "PAUSED" and (
                    payload.booking_participant_id is None
                    or payload.booking_participant_id == open_session.booking_participant_id
                ):
                    return self.resume_session(
                        session_id=open_session.id,
                        payload=SessionActionRequest(
                            verification_mode=effective_mode,
                            reason=override_reason if is_manual else (payload.notes or "Re-entry check-in"),
                        ),
                        actor=actor,
                        capacity_override=payload.capacity_override,
                        capacity_override_reason=payload.capacity_override_reason,
                        device_id=payload.device_id,
                        biometric_id=None if is_manual else biometric_id,
                        ip_address=ip_address,
                        user_agent=user_agent,
                    )
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Customer '{customer.full_name}' already has an {open_session.session_status} session ({open_session.session_code}).",
                )

            wants_membership = bool(payload.use_membership or payload.customer_membership_id)
            if participant is None and not (wants_membership and payload.sport_id is not None):
                participant = self.repo.find_pending_participant_for_customer(customer.id)

            booking: Optional[Booking] = None
            if participant is not None:
                if participant.participant_status != "PENDING":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Booking participant is already {participant.participant_status}.",
                    )
                booking = self.db.get(Booking, participant.booking_id)
                if booking is None or booking.booking_status == "CANCELLED":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Associated booking is cancelled or invalid.",
                    )
                sport_id = booking.sport_id
            elif wants_membership and payload.sport_id is not None:
                sport_id = payload.sport_id
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"No pending booking allowance found for '{customer.full_name}'. Create a booking or check in with an active membership and sport.",
                )

            sport = self.db.get(Sport, sport_id)
            if sport is None or not sport.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Sport is unavailable or inactive.",
                )

            linked_membership = None
            if wants_membership:
                linked_membership = MembershipService(self.db).validate_membership_for_checkin(
                    customer_id=customer.id,
                    sport_id=sport.id,
                    customer_membership_id=payload.customer_membership_id,
                )
                # Satisfy DB allowed_minutes > 0 constraint for walk-in memberships without assigning full wallet as booking time;
                # API/timer treat customer_membership_id without booking_participant_id as MEMBERSHIP_OPEN.
                remaining_whole_mins = max(
                    1,
                    (
                        linked_membership.remaining_seconds
                        + (linked_membership.grace_remaining_seconds or 0)
                    )
                    // 60,
                )
                allowed_minutes = (
                    participant.allocated_minutes
                    if participant is not None
                    else min(60, remaining_whole_mins)
                )
            else:
                # Verify booking/participant payment settlement before starting timer
                if participant is not None and booking is not None and participant.unit_price > Decimal("0.00"):
                    part_settled = participant.paid_amount >= participant.unit_price
                    booking_settled = booking.payment_status == "PAID"
                    if not (part_settled or booking_settled or booking.admin_payment_exception):
                        if payload.payment_override:
                            if actor.role.name != "ADMIN":
                                raise HTTPException(
                                    status_code=status.HTTP_403_FORBIDDEN,
                                    detail="Only ADMIN users can approve check-in payment exceptions.",
                                )
                            if not payload.payment_override_reason or len(payload.payment_override_reason.strip()) < 3:
                                raise HTTPException(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="Admin payment override requires a mandatory reason.",
                                )
                        else:
                            has_pending_upi = self.db.scalar(
                                select(Payment.id).where(
                                    Payment.booking_id == booking.id,
                                    Payment.payment_method == "UPI_GPAY",
                                    Payment.payment_status == "PENDING",
                                    Payment.playing_session_id.is_(None),
                                )
                            )
                            if has_pending_upi is not None:
                                raise HTTPException(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail=(
                                        "UPI/GPay payment verification (UTR) is still PENDING for this booking. "
                                        "Verify the UPI transaction before check-in or obtain an Admin exception."
                                    ),
                                )
                            part_due = max(Decimal("0.00"), participant.unit_price - participant.paid_amount)
                            bk_due = max(Decimal("0.00"), booking.total_amount - booking.paid_amount)
                            outstanding = part_due if part_due > Decimal("0.00") else bk_due
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail=(
                                    f"Payment settlement required before check-in (outstanding balance: ₹{outstanding}). "
                                    "Collect payment or obtain an Admin payment exception."
                                ),
                            )
                allowed_minutes = participant.allocated_minutes

            self._acquire_capacity_slot(
                sport=sport,
                capacity_override=payload.capacity_override,
                override_reason=payload.capacity_override_reason,
                actor=actor,
            )

            seq = self.repo.next_session_sequence(now_utc.astimezone(IST_TZ).year)
            session_code = f"SES-{now_utc.astimezone(IST_TZ).year}-{seq:06d}"
            is_open_membership = linked_membership is not None and participant is None
            expected_end_at = now_utc if is_open_membership else now_utc + timedelta(minutes=allowed_minutes)

            session = PlayingSession(
                session_code=session_code,
                customer_id=customer.id,
                booking_id=booking.id if booking else None,
                booking_participant_id=participant.id if participant else None,
                sport_id=sport.id,
                customer_membership_id=linked_membership.id if linked_membership else None,
                check_in_at=now_utc,
                expected_end_at=expected_end_at,
                last_resumed_at=now_utc,
                total_paused_seconds=0,
                accumulated_active_seconds=0,
                allowed_minutes=allowed_minutes,
                consumed_minutes=0,
                overtime_minutes=0,
                additional_charge=Decimal("0.00"),
                session_status="ACTIVE",
                capacity_override_used=payload.capacity_override,
                capacity_override_reason=payload.capacity_override_reason.strip()
                if payload.capacity_override_reason
                else None,
                checked_in_by=actor.id,
                notes=payload.notes.strip() if payload.notes else None,
            )
            self.db.add(session)
            self.db.flush()

            if participant is not None and booking is not None:
                participant.participant_status = "CHECKED_IN"
                self._sync_parent_booking_status(booking.id)

            verification_audit = self._audit_verification_fields(
                verification_mode=effective_mode,
                manual_override_reason=override_reason,
                biometric_id=biometric_id,
                actor=actor,
            )

            self.db.add(
                AttendanceEvent(
                    playing_session_id=session.id,
                    customer_id=customer.id,
                    biometric_id=None if is_manual else biometric_id,
                    event_type="CHECK_IN",
                    verification_mode=effective_mode,
                    device_id=payload.device_id,
                    recorded_by=actor.id,
                    reason=override_reason if is_manual else payload.notes,
                    event_timestamp=now_utc,
                    metadata_json={
                        "booking_id": str(booking.id) if booking else None,
                        "booking_reference": booking.booking_reference if booking else None,
                        "customer_membership_id": str(linked_membership.id) if linked_membership else None,
                        "membership_balance_before_minutes": (
                            linked_membership.remaining_minutes if linked_membership else None
                        ),
                        "membership_balance_before_seconds": (
                            linked_membership.remaining_seconds if linked_membership else None
                        ),
                        "sport": sport.name,
                        "allowed_minutes": allowed_minutes,
                        "capacity_override": payload.capacity_override,
                        **verification_audit,
                    },
                )
            )
            if payload.capacity_override:
                self.db.add(
                    AttendanceEvent(
                        playing_session_id=session.id,
                        customer_id=customer.id,
                        event_type="ADMIN_OVERRIDE",
                        verification_mode="ADMIN_OVERRIDE",
                        recorded_by=actor.id,
                        reason=payload.capacity_override_reason,
                        event_timestamp=now_utc,
                        metadata_json={"sport": sport.name, "context": "CHECK_IN_CAPACITY_OVERRIDE"},
                    )
                )

            self.audit.create(
                action="SESSION_CHECKED_IN",
                resource_type="playing_session",
                resource_id=str(session.id),
                actor_user_id=actor.id,
                actor_role=actor.role.name,
                ip_address=ip_address,
                user_agent=user_agent,
                details={
                    "session_code": session.session_code,
                    "customer_id": str(customer.id),
                    "booking_id": str(booking.id) if booking else None,
                    "sport": sport.name,
                    "check_in_at": now_utc.isoformat(),
                    "allowed_minutes": session.allowed_minutes,
                    "customer_membership_id": str(linked_membership.id) if linked_membership else None,
                    "membership_balance_before_minutes": (
                        linked_membership.remaining_minutes if linked_membership else None
                    ),
                    "membership_balance_before_seconds": (
                        linked_membership.remaining_seconds if linked_membership else None
                    ),
                    "capacity_override": payload.capacity_override,
                    "capacity_override_reason": payload.capacity_override_reason,
                    **verification_audit,
                },
            )
            self.db.commit()
            loaded = self.repo.get_by_id(session.id)
            return self._to_session_read(loaded or session, now_utc)
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Customer already has an active or paused session.",
            ) from exc
        except Exception:
            self.db.rollback()
            raise

    def pause_session(
        self,
        *,
        session_id: uuid.UUID,
        payload: SessionActionRequest,
        actor: User,
        record_checkout_event: bool = False,
        device_id: Optional[str] = None,
        biometric_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        """Pause an active/overtime session, preserving remaining allowance and freeing capacity."""
        now_utc = datetime.now(timezone.utc)
        session = self.repo.get_by_id(session_id, for_update=True)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playing session not found.")
        if session.session_status not in ("ACTIVE", "OVERTIME"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot pause a session in {session.session_status} state.",
            )

        elapsed_seconds, _, overtime_seconds = self._compute_timers(session, now_utc)
        session.accumulated_active_seconds = elapsed_seconds
        session.consumed_minutes = elapsed_seconds // 60
        session.overtime_minutes = math.ceil(overtime_seconds / 60) if overtime_seconds > 0 else 0
        session.paused_at = now_utc
        session.last_resumed_at = None
        session.session_status = "PAUSED"

        self._release_capacity_slot(session.sport_id)

        verification_audit = self._audit_verification_fields(
            verification_mode=payload.verification_mode,
            manual_override_reason=payload.reason,
            biometric_id=biometric_id,
            actor=actor,
        )

        self.db.add(
            AttendanceEvent(
                playing_session_id=session.id,
                customer_id=session.customer_id,
                biometric_id=None if verification_audit["manual_override"] else biometric_id,
                event_type="PAUSE",
                verification_mode=payload.verification_mode,
                device_id=device_id,
                recorded_by=actor.id,
                reason=payload.reason,
                event_timestamp=now_utc,
                metadata_json={
                    "elapsed_seconds": elapsed_seconds,
                    "via_checkout": record_checkout_event,
                    **verification_audit,
                },
            )
        )
        if record_checkout_event:
            self.db.add(
                AttendanceEvent(
                    playing_session_id=session.id,
                    customer_id=session.customer_id,
                    biometric_id=None if verification_audit["manual_override"] else biometric_id,
                    event_type="CHECK_OUT",
                    verification_mode=payload.verification_mode,
                    device_id=device_id,
                    recorded_by=actor.id,
                    reason=payload.reason or "Temporary exit (session paused)",
                    event_timestamp=now_utc,
                    metadata_json={"action": "PAUSE", **verification_audit},
                )
            )

        self.audit.create(
            action="SESSION_PAUSED",
            resource_type="playing_session",
            resource_id=str(session.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "session_code": session.session_code,
                "customer_id": str(session.customer_id),
                "booking_id": str(session.booking_id) if session.booking_id else None,
                "elapsed_seconds": elapsed_seconds,
                "paused_at": now_utc.isoformat(),
                **verification_audit,
            },
        )

        self.db.commit()
        loaded = self.repo.get_by_id(session.id)
        return self._to_session_read(loaded or session, now_utc)

    def resume_session(
        self,
        *,
        session_id: uuid.UUID,
        payload: SessionActionRequest,
        actor: User,
        capacity_override: bool = False,
        capacity_override_reason: Optional[str] = None,
        device_id: Optional[str] = None,
        biometric_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        """Resume a paused session after checking re-entry policy and sport capacity."""
        now_utc = datetime.now(timezone.utc)
        session = self.repo.get_by_id(session_id, for_update=True)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playing session not found.")
        if session.session_status != "PAUSED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot resume a session in {session.session_status} state.",
            )

        cap = self.repo.get_capacity_for_sport(session.sport_id, for_update=True)
        paused_at = _as_utc(session.paused_at) or now_utc
        paused_seconds = max(0, int((now_utc - paused_at).total_seconds()))
        since_check_in_hours = (now_utc - (_as_utc(session.check_in_at) or now_utc)).total_seconds() / 3600

        if cap is not None:
            if since_check_in_hours > cap.session_expiry_hours and actor.role.name != "ADMIN":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Session expired after {cap.session_expiry_hours} hours from initial check-in.",
                )
            if (
                cap.reentry_window_minutes > 0
                and paused_seconds > cap.reentry_window_minutes * 60
                and actor.role.name != "ADMIN"
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Re-entry window ({cap.reentry_window_minutes} mins) exceeded. "
                        "Admin approval required to resume."
                    ),
                )

        self._acquire_capacity_slot(
            sport=session.sport,
            capacity_override=capacity_override,
            override_reason=capacity_override_reason,
            actor=actor,
        )

        session.total_paused_seconds += paused_seconds
        _, remaining_seconds, overtime_seconds = self._compute_timers(session, now_utc)
        is_open_membership = (
            session.customer_membership_id is not None and session.booking_participant_id is None
        )
        session.last_resumed_at = now_utc
        session.paused_at = None
        session.expected_end_at = (
            now_utc
            if is_open_membership
            else now_utc + timedelta(seconds=remaining_seconds)
        )
        session.session_status = "OVERTIME" if overtime_seconds > 0 else "ACTIVE"

        verification_audit = self._audit_verification_fields(
            verification_mode=payload.verification_mode,
            manual_override_reason=payload.reason,
            biometric_id=biometric_id,
            actor=actor,
        )

        self.db.add(
            AttendanceEvent(
                playing_session_id=session.id,
                customer_id=session.customer_id,
                biometric_id=None if verification_audit["manual_override"] else biometric_id,
                event_type="RESUME",
                verification_mode=payload.verification_mode,
                device_id=device_id,
                recorded_by=actor.id,
                reason=payload.reason,
                event_timestamp=now_utc,
                metadata_json={
                    "paused_seconds": paused_seconds,
                    "remaining_seconds": remaining_seconds,
                    **verification_audit,
                },
            )
        )

        self.audit.create(
            action="SESSION_RESUMED",
            resource_type="playing_session",
            resource_id=str(session.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "session_code": session.session_code,
                "customer_id": str(session.customer_id),
                "booking_id": str(session.booking_id) if session.booking_id else None,
                "remaining_seconds": remaining_seconds,
                "resumed_at": now_utc.isoformat(),
                **verification_audit,
            },
        )

        self.db.commit()
        loaded = self.repo.get_by_id(session.id)
        return self._to_session_read(loaded or session, now_utc)

    def complete_session(
        self,
        *,
        session_id: uuid.UUID,
        payload: SessionActionRequest,
        actor: User,
        device_id: Optional[str] = None,
        biometric_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        additional_payment: Optional[CheckoutPaymentInput] = None,
    ) -> SessionRead:
        """Finalize session on checkout, compute consumed/overtime minutes, and free occupancy if held."""
        now_utc = datetime.now(timezone.utc)
        session = self.repo.get_by_id(session_id, for_update=True)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playing session not found.")
        if session.session_status in ("COMPLETED", "CANCELLED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Session is already {session.session_status}.",
            )

        was_occupying = session.session_status in ("ACTIVE", "OVERTIME")
        elapsed_seconds, _, overtime_seconds = self._compute_timers(session, now_utc)
        if session.session_status == "PAUSED" and session.paused_at is not None:
            paused_extra = max(0, int((now_utc - _as_utc(session.paused_at)).total_seconds()))
            session.total_paused_seconds += paused_extra

        consumed_minutes = elapsed_seconds // 60 if elapsed_seconds > 0 else 0

        membership_balance_change: Optional[dict] = None
        if session.customer_membership_id is not None:
            # Deduct ONLY actual accumulated active seconds (no minimum duration, increment, or rounding)
            deducted_seconds, uncovered_seconds = MembershipService(self.db).deduct_session_usage(
                membership_id=session.customer_membership_id,
                playing_session_id=session.id,
                actual_active_seconds=elapsed_seconds,
                actor=actor,
            )
            ms_after = self.db.get(CustomerMembership, session.customer_membership_id)
            if ms_after is not None:
                after_total_secs = ms_after.remaining_seconds + (ms_after.grace_remaining_seconds or 0)
                before_secs = after_total_secs + deducted_seconds
                membership_balance_change = {
                    "customer_membership_id": str(ms_after.id),
                    "deducted_seconds": deducted_seconds,
                    "balance_before_seconds": before_secs,
                    "balance_after_seconds": after_total_secs,
                    "actual_remaining_seconds": ms_after.remaining_seconds,
                    "grace_remaining_seconds": ms_after.grace_remaining_seconds,
                    "deducted_minutes": deducted_seconds // 60,
                    "balance_before_minutes": before_secs // 60,
                    "balance_after_minutes": after_total_secs // 60,
                    "membership_status": ms_after.status,
                }
            overtime_minutes = math.ceil(uncovered_seconds / 60) if uncovered_seconds > 0 else 0
            additional_charge = self._compute_overtime_charge(
                sport=session.sport,
                overtime_minutes=overtime_minutes,
                on_date=now_utc.astimezone(IST_TZ).date(),
            )
        else:
            overtime_minutes = math.ceil(overtime_seconds / 60) if overtime_seconds > 0 else 0
            additional_charge = self._compute_overtime_charge(
                sport=session.sport,
                overtime_minutes=overtime_minutes,
                on_date=now_utc.astimezone(IST_TZ).date(),
            )

        session.accumulated_active_seconds = elapsed_seconds
        session.consumed_minutes = consumed_minutes
        session.overtime_minutes = overtime_minutes
        session.additional_charge = additional_charge
        session.check_out_at = now_utc
        session.paused_at = None
        session.last_resumed_at = None
        session.session_status = "COMPLETED"
        session.checked_out_by = actor.id

        if additional_charge > Decimal("0.00"):
            self.db.add(
                SessionCharge(
                    playing_session_id=session.id,
                    customer_id=session.customer_id,
                    charge_type="OVERTIME",
                    minutes_billed=overtime_minutes,
                    amount=additional_charge,
                    created_by=actor.id,
                )
            )

        if was_occupying:
            self._release_capacity_slot(session.sport_id)

        if session.booking_participant_id is not None:
            part = self.db.get(BookingParticipant, session.booking_participant_id)
            if part is not None:
                part.consumed_minutes = consumed_minutes
                part.participant_status = "COMPLETED"
                self._sync_parent_booking_status(part.booking_id)

        verification_audit = self._audit_verification_fields(
            verification_mode=payload.verification_mode,
            manual_override_reason=payload.reason,
            biometric_id=biometric_id,
            actor=actor,
        )

        self.db.add(
            AttendanceEvent(
                playing_session_id=session.id,
                customer_id=session.customer_id,
                biometric_id=None if verification_audit["manual_override"] else biometric_id,
                event_type="CHECK_OUT",
                verification_mode=payload.verification_mode,
                device_id=device_id,
                recorded_by=actor.id,
                reason=payload.reason,
                event_timestamp=now_utc,
                metadata_json={
                    "consumed_minutes": consumed_minutes,
                    "overtime_minutes": overtime_minutes,
                    "additional_charge": str(additional_charge),
                    "membership_balance_change": membership_balance_change,
                    **verification_audit,
                },
            )
        )

        self.audit.create(
            action="SESSION_COMPLETED",
            resource_type="playing_session",
            resource_id=str(session.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "session_code": session.session_code,
                "customer_id": str(session.customer_id),
                "booking_id": str(session.booking_id) if session.booking_id else None,
                "check_in_at": (_as_utc(session.check_in_at) or now_utc).isoformat(),
                "check_out_at": now_utc.isoformat(),
                "consumed_minutes": consumed_minutes,
                "overtime_minutes": overtime_minutes,
                "additional_charge": str(additional_charge),
                "membership_balance_change": membership_balance_change,
                **verification_audit,
            },
        )
        if additional_payment is not None:
            if additional_charge <= Decimal("0.00"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No additional or overtime charges are due for this session.",
                )
            if additional_payment.payment_method == "CASH" and not additional_payment.confirm_cash_collected:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Staff must confirm Cash collection for additional session charges.",
                )
            self.db.flush()
            BillingService(self.db).create_payment(
                payload=PaymentCreate(
                    customer_id=session.customer_id,
                    playing_session_id=session.id,
                    transaction_type="OVERTIME" if overtime_minutes > 0 else "SESSION_EXTRA_CHARGE",
                    amount=additional_payment.amount,
                    payment_method=additional_payment.payment_method,
                    upi_transaction_ref=additional_payment.upi_transaction_ref,
                    verify_now=additional_payment.verify_now,
                    confirm_upi_received=additional_payment.confirm_upi_received,
                    idempotency_key=additional_payment.idempotency_key,
                    notes=additional_payment.notes
                    or f"Additional playing/overtime charge at checkout ({session.session_code})",
                ),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
                commit=False,
            )

        self.db.commit()
        loaded = self.repo.get_by_id(session.id)
        return self._to_session_read(loaded or session, now_utc)

    def check_out(
        self,
        *,
        payload: CheckOutRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        """Check out via biometric verification or controlled manual override to PAUSE or COMPLETE."""
        effective_mode, is_manual, override_reason = self._validate_verification(
            verification_mode=payload.verification_mode,
            manual_override=payload.manual_override,
            reason=payload.reason,
            device_id=payload.device_id,
            biometric_token=payload.biometric_token,
            actor=actor,
        )

        biometric_id: Optional[uuid.UUID] = None
        session: Optional[PlayingSession] = None

        if payload.session_id is not None:
            session = self.repo.get_by_id(payload.session_id)

        if not is_manual and payload.biometric_token:
            verify_result = self.biometric_adapter.identify(
                device_id=payload.device_id,
                simulated_template_ref=payload.biometric_token,
            )
            if not verify_result.matched:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=verify_result.error_message or "Biometric verification failed.",
                )
            match = self.repo.find_customer_by_biometric_token(payload.biometric_token)
            if match is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No active enrolled customer matches this biometric fingerprint/token.",
                )
            cust, bio = match
            if session is not None and session.customer_id != cust.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Biometric scan does not match the customer for this playing session.",
                )
            if payload.customer_id is not None and payload.customer_id != cust.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Biometric scan does not match the specified customer.",
                )
            biometric_id = bio.id if bio else None
            if session is None:
                session = self.repo.get_open_session_for_customer(cust.id)
        elif session is None and payload.customer_id is not None:
            session = self.repo.get_open_session_for_customer(payload.customer_id)

        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active or paused playing session found for checkout.",
            )

        action_req = SessionActionRequest(
            verification_mode=effective_mode,
            reason=override_reason if is_manual else payload.reason,
        )
        if payload.action == "PAUSE":
            return self.pause_session(
                session_id=session.id,
                payload=action_req,
                actor=actor,
                record_checkout_event=True,
                device_id=payload.device_id,
                biometric_id=None if is_manual else biometric_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        return self.complete_session(
            session_id=session.id,
            payload=action_req,
            actor=actor,
            device_id=payload.device_id,
            biometric_id=None if is_manual else biometric_id,
            ip_address=ip_address,
            user_agent=user_agent,
            additional_payment=payload.additional_payment,
        )

    def correct_session(
        self,
        *,
        session_id: uuid.UUID,
        payload: ManualCorrectionRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        """Apply an audited manual correction while preserving immutable attendance history."""
        now_utc = datetime.now(timezone.utc)
        session = self.repo.get_by_id(session_id, for_update=True)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playing session not found.")

        if payload.correction_type == "FORCE_PAUSE":
            res = self.pause_session(
                session_id=session.id,
                payload=SessionActionRequest(verification_mode="MANUAL_STAFF", reason=payload.reason),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.add(
                AttendanceEvent(
                    playing_session_id=session.id,
                    customer_id=session.customer_id,
                    event_type="MANUAL_CORRECTION",
                    verification_mode="MANUAL_STAFF",
                    recorded_by=actor.id,
                    reason=payload.reason,
                    event_timestamp=now_utc,
                    metadata_json={"correction_type": payload.correction_type},
                )
            )
            self.db.commit()
            return res

        if payload.correction_type == "FORCE_RESUME":
            res = self.resume_session(
                session_id=session.id,
                payload=SessionActionRequest(verification_mode="MANUAL_STAFF", reason=payload.reason),
                actor=actor,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            self.db.add(
                AttendanceEvent(
                    playing_session_id=session.id,
                    customer_id=session.customer_id,
                    event_type="MANUAL_CORRECTION",
                    verification_mode="MANUAL_STAFF",
                    recorded_by=actor.id,
                    reason=payload.reason,
                    event_timestamp=now_utc,
                    metadata_json={"correction_type": payload.correction_type},
                )
            )
            self.db.commit()
            return res

        if payload.correction_type == "CANCEL_MISTAKEN_CHECK_IN":
            if session.session_status == "CANCELLED":
                raise HTTPException(status_code=400, detail="Session is already cancelled.")
            was_occupying = session.session_status in ("ACTIVE", "OVERTIME")
            orig_status = session.session_status
            session.session_status = "CANCELLED"
            session.last_resumed_at = None
            session.paused_at = None
            if was_occupying:
                self._release_capacity_slot(session.sport_id)
            if session.booking_participant_id is not None:
                part = self.db.get(BookingParticipant, session.booking_participant_id)
                if part is not None and part.participant_status == "CHECKED_IN":
                    part.participant_status = "PENDING"
                    self._sync_parent_booking_status(part.booking_id)

            self.db.add(
                AttendanceEvent(
                    playing_session_id=session.id,
                    customer_id=session.customer_id,
                    event_type="MANUAL_CORRECTION",
                    verification_mode="MANUAL_STAFF",
                    recorded_by=actor.id,
                    reason=payload.reason,
                    event_timestamp=now_utc,
                    metadata_json={
                        "correction_type": payload.correction_type,
                        "previous_status": orig_status,
                    },
                )
            )
            self.audit.create(
                action="SESSION_MANUAL_CORRECTION",
                resource_type="playing_session",
                resource_id=str(session.id),
                actor_user_id=actor.id,
                actor_role=actor.role.name,
                ip_address=ip_address,
                user_agent=user_agent,
                details={
                    "correction_type": payload.correction_type,
                    "reason": payload.reason,
                    "previous_status": orig_status,
                },
            )
            self.db.commit()
            loaded = self.repo.get_by_id(session.id)
            return self._to_session_read(loaded or session, now_utc)

        if payload.corrected_timestamp is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="corrected_timestamp is required for timestamp corrections.",
            )
        corrected_utc = _as_utc(payload.corrected_timestamp)

        if payload.correction_type == "CORRECT_CHECK_IN":
            original_ts = _as_utc(session.check_in_at)
            if session.check_out_at and corrected_utc > _as_utc(session.check_out_at):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Corrected check-in time cannot be after check-out time.",
                )
            session.check_in_at = corrected_utc
            if session.total_paused_seconds == 0 and session.accumulated_active_seconds == 0:
                session.last_resumed_at = corrected_utc if session.session_status in ("ACTIVE", "OVERTIME") else None
                session.expected_end_at = corrected_utc + timedelta(minutes=session.allowed_minutes)
            elif session.session_status == "COMPLETED" and session.check_out_at:
                total_secs = max(0, int((_as_utc(session.check_out_at) - corrected_utc).total_seconds()) - session.total_paused_seconds)
                session.accumulated_active_seconds = total_secs
                session.consumed_minutes = math.ceil(total_secs / 60)
                if session.customer_membership_id is not None and session.booking_participant_id is None:
                    ms = self._get_linked_membership(session)
                    wallet_rem = (ms.remaining_seconds + (ms.grace_remaining_seconds or 0)) if ms else 0
                    ot_secs = max(0, total_secs - wallet_rem)
                elif session.allowed_minutes > 0:
                    ot_secs = max(0, total_secs - session.allowed_minutes * 60)
                else:
                    ot_secs = 0
                session.overtime_minutes = math.ceil(ot_secs / 60) if ot_secs > 0 else 0
                session.additional_charge = self._compute_overtime_charge(
                    sport=session.sport,
                    overtime_minutes=session.overtime_minutes,
                    on_date=_as_utc(session.check_out_at).astimezone(IST_TZ).date(),
                )
        elif payload.correction_type == "CORRECT_CHECK_OUT":
            check_in_utc = _as_utc(session.check_in_at)
            if corrected_utc < check_in_utc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Corrected check-out time cannot be before check-in time.",
                )
            original_ts = _as_utc(session.check_out_at)
            was_occupying = session.session_status in ("ACTIVE", "OVERTIME")
            total_secs = max(0, int((corrected_utc - check_in_utc).total_seconds()) - session.total_paused_seconds)
            session.check_out_at = corrected_utc
            session.accumulated_active_seconds = total_secs
            session.consumed_minutes = math.ceil(total_secs / 60)
            if session.customer_membership_id is not None and session.booking_participant_id is None:
                ms = self._get_linked_membership(session)
                wallet_rem = (ms.remaining_seconds + (ms.grace_remaining_seconds or 0)) if ms else 0
                ot_secs = max(0, total_secs - wallet_rem)
            elif session.allowed_minutes > 0:
                ot_secs = max(0, total_secs - session.allowed_minutes * 60)
            else:
                ot_secs = 0
            session.overtime_minutes = math.ceil(ot_secs / 60) if ot_secs > 0 else 0
            session.additional_charge = self._compute_overtime_charge(
                sport=session.sport,
                overtime_minutes=session.overtime_minutes,
                on_date=corrected_utc.astimezone(IST_TZ).date(),
            )
            session.session_status = "COMPLETED"
            session.last_resumed_at = None
            session.paused_at = None
            session.checked_out_by = actor.id
            if was_occupying:
                self._release_capacity_slot(session.sport_id)
            if session.booking_participant_id is not None:
                part = self.db.get(BookingParticipant, session.booking_participant_id)
                if part is not None:
                    part.consumed_minutes = session.consumed_minutes
                    part.participant_status = "COMPLETED"
                    self._sync_parent_booking_status(part.booking_id)

        self.db.add(
            AttendanceEvent(
                playing_session_id=session.id,
                customer_id=session.customer_id,
                event_type="MANUAL_CORRECTION",
                verification_mode="MANUAL_STAFF",
                recorded_by=actor.id,
                reason=payload.reason,
                event_timestamp=now_utc,
                metadata_json={
                    "correction_type": payload.correction_type,
                    "original_timestamp": original_ts.isoformat() if original_ts else None,
                    "corrected_timestamp": corrected_utc.isoformat(),
                    "reason": payload.reason,
                },
            )
        )
        self.audit.create(
            action="SESSION_MANUAL_CORRECTION",
            resource_type="playing_session",
            resource_id=str(session.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "correction_type": payload.correction_type,
                "original_timestamp": original_ts.isoformat() if original_ts else None,
                "corrected_timestamp": corrected_utc.isoformat(),
                "reason": payload.reason,
            },
        )
        self.db.commit()
        loaded = self.repo.get_by_id(session.id)
        return self._to_session_read(loaded or session, now_utc)

    def list_sessions(
        self,
        *,
        status_filter: Optional[str] = None,
        sport_id: Optional[uuid.UUID] = None,
        customer_id: Optional[uuid.UUID] = None,
        search: Optional[str] = None,
    ) -> List[SessionRead]:
        now_utc = datetime.now(timezone.utc)
        sessions = self.repo.list_sessions(
            status=status_filter,
            sport_id=sport_id,
            customer_id=customer_id,
            search=search,
        )
        dirty = False
        for s in sessions:
            if self._sync_overtime_state(s, now_utc):
                dirty = True
        if dirty:
            self.db.commit()
        return [self._to_session_read(s, now_utc) for s in sessions]

    def get_active_sessions(self) -> ActiveSessionsResponse:
        now_utc = datetime.now(timezone.utc)
        sessions = self.repo.list_sessions(active_only=True)
        dirty = False
        for s in sessions:
            if self._sync_overtime_state(s, now_utc):
                dirty = True
        if dirty:
            self.db.commit()
        return ActiveSessionsResponse(
            server_time_utc=now_utc,
            sessions=[self._to_session_read(s, now_utc) for s in sessions],
        )

    def get_session(self, session_id: uuid.UUID) -> SessionRead:
        now_utc = datetime.now(timezone.utc)
        session = self.repo.get_by_id(session_id)
        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playing session not found.")
        if self._sync_overtime_state(session, now_utc):
            self.db.commit()
        return self._to_session_read(session, now_utc)

    def list_attendance(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        session_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = None,
    ) -> List[AttendanceEventRead]:
        events = self.repo.list_attendance_events(
            customer_id=customer_id,
            session_id=session_id,
            event_type=event_type,
        )
        return [self._to_attendance_read(e) for e in events]

    def list_capacities(self) -> List[SportOccupancyRead]:
        return self.get_occupancy_dashboard().sports

    def update_capacity(
        self,
        *,
        sport_id: uuid.UUID,
        payload: FacilityCapacityUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SportOccupancyRead:
        cap = self.repo.get_capacity_for_sport(sport_id, for_update=True)
        if cap is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sport capacity not found.")

        changes = {}
        if payload.max_players is not None:
            cap.max_players = payload.max_players
            changes["max_players"] = payload.max_players
        if payload.allow_admin_override is not None:
            cap.allow_admin_override = payload.allow_admin_override
            changes["allow_admin_override"] = payload.allow_admin_override
        if payload.reentry_window_minutes is not None:
            cap.reentry_window_minutes = payload.reentry_window_minutes
            changes["reentry_window_minutes"] = payload.reentry_window_minutes
        if payload.session_expiry_hours is not None:
            cap.session_expiry_hours = payload.session_expiry_hours
            changes["session_expiry_hours"] = payload.session_expiry_hours
        cap.updated_by = actor.id

        self.audit.create(
            action="FACILITY_CAPACITY_UPDATED",
            resource_type="facility_capacity",
            resource_id=str(cap.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"sport": cap.sport.name, "changes": changes},
        )
        self.db.commit()
        dashboard = self.get_occupancy_dashboard()
        return next(s for s in dashboard.sports if s.sport_id == sport_id)

    def admin_capacity_override_check_in(
        self,
        *,
        payload: CapacityOverrideRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> SessionRead:
        return self.check_in(
            payload=CheckInRequest(
                customer_id=payload.customer_id,
                booking_participant_id=payload.booking_participant_id,
                verification_mode="ADMIN_OVERRIDE",
                capacity_override=True,
                capacity_override_reason=payload.reason,
                notes=payload.notes,
            ),
            actor=actor,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    def get_occupancy_dashboard(self) -> FacilityOccupancyDashboardRead:
        now_utc = datetime.now(timezone.utc)
        capacities = self.repo.list_capacities()
        open_sessions = self.repo.list_sessions(active_only=True)
        completed_sessions = self.repo.list_sessions(status="COMPLETED", limit=8)

        dirty = False
        for s in open_sessions:
            if self._sync_overtime_state(s, now_utc):
                dirty = True
        if dirty:
            self.db.commit()

        open_reads = [self._to_session_read(s, now_utc) for s in open_sessions]
        completed_reads = [self._to_session_read(s, now_utc) for s in completed_sessions]

        sport_cards: List[SportOccupancyRead] = []
        for cap in capacities:
            sport_sessions = [s for s in open_reads if s.sport_id == cap.sport_id]
            active_count = sum(1 for s in sport_sessions if s.session_status == "ACTIVE")
            paused_count = sum(1 for s in sport_sessions if s.session_status == "PAUSED")
            overtime_count = sum(1 for s in sport_sessions if s.session_status == "OVERTIME")
            nearing = sum(
                1
                for s in sport_sessions
                if s.session_status == "ACTIVE" and 0 < s.remaining_seconds <= 900
            )
            occ = cap.current_occupancy
            avail = max(0, cap.max_players - occ)
            util = round((occ / cap.max_players) * 100, 1) if cap.max_players > 0 else 0.0
            sport_cards.append(
                SportOccupancyRead(
                    sport_id=cap.sport_id,
                    sport_name=cap.sport.name,
                    sport_slug=cap.sport.slug,
                    max_players=cap.max_players,
                    current_occupancy=occ,
                    available_capacity=avail,
                    utilization_pct=util,
                    allow_admin_override=cap.allow_admin_override,
                    reentry_window_minutes=cap.reentry_window_minutes,
                    session_expiry_hours=cap.session_expiry_hours,
                    active_count=active_count,
                    paused_count=paused_count,
                    overtime_count=overtime_count,
                    nearing_completion_count=nearing,
                )
            )

        nearing_list = [
            s for s in open_reads if s.session_status == "ACTIVE" and 0 < s.remaining_seconds <= 900
        ]
        overtime_list = [s for s in open_reads if s.session_status == "OVERTIME"]
        recent_check_ins = sorted(open_reads, key=lambda s: s.check_in_at, reverse=True)[:8]
        recent_check_outs = sorted(
            completed_reads,
            key=lambda s: s.check_out_at or s.updated_at,
            reverse=True,
        )[:8]

        return FacilityOccupancyDashboardRead(
            server_time_utc=now_utc,
            total_active_players=sum(c.current_occupancy for c in capacities),
            total_paused_players=sum(1 for s in open_reads if s.session_status == "PAUSED"),
            total_overtime_players=len(overtime_list),
            sports=sport_cards,
            nearing_completion=nearing_list,
            overtime_sessions=overtime_list,
            recent_check_ins=recent_check_ins,
            recent_check_outs=recent_check_outs,
        )
