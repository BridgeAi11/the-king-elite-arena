from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from typing import Dict, List, Optional
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.booking import Booking, BookingParticipant
from app.models.customer import Customer
from app.models.facility import Sport
from app.models.membership import CustomerMembership, MembershipTransaction
from app.models.payment import Invoice, InvoiceItem, Payment
from app.models.session import PlayingSession
from app.repositories.audit_repository import AuditRepository
from app.repositories.billing_repository import BillingRepository
from app.repositories.membership_repository import MembershipRepository
from app.schemas.billing import (
    DailyRevenuePoint,
    InvoiceCreate,
    InvoiceItemRead,
    InvoiceRead,
    MembershipSummaryReport,
    PaymentCreate,
    PaymentRead,
    PaymentRefundRequest,
    PaymentSummaryReport,
    PaymentVerifyRequest,
    RevenueReportResponse,
    SportRevenueBreakdown,
)

IST_TZ = ZoneInfo("Asia/Kolkata")


class BillingService:
    """Counter payments (Cash / verified UPI), immutable invoices, and financial reports."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = BillingRepository(db)
        self.membership_repo = MembershipRepository(db)
        self.audit = AuditRepository(db)

    def _to_payment_read(
        self,
        p: Payment,
        booking_refs: Optional[dict[uuid.UUID, str]] = None,
        session_codes: Optional[dict[uuid.UUID, str]] = None,
        invoice_numbers: Optional[dict[uuid.UUID, str]] = None,
    ) -> PaymentRead:
        booking_ref = None
        if p.booking_id:
            if booking_refs is not None:
                booking_ref = booking_refs.get(p.booking_id)
            else:
                bk = self.db.get(Booking, p.booking_id)
                booking_ref = bk.booking_reference if bk else None
        session_code = None
        if p.playing_session_id:
            if session_codes is not None:
                session_code = session_codes.get(p.playing_session_id)
            else:
                sess = self.db.get(PlayingSession, p.playing_session_id)
                session_code = sess.session_code if sess else None
        inv_num = None
        if p.invoice_id:
            if invoice_numbers is not None:
                inv_num = invoice_numbers.get(p.invoice_id)
            else:
                inv = self.db.get(Invoice, p.invoice_id)
                inv_num = inv.invoice_number if inv else None

        return PaymentRead(
            id=p.id,
            receipt_number=p.receipt_number,
            idempotency_key=p.idempotency_key,
            customer_id=p.customer_id,
            customer_name=p.customer.full_name,
            customer_code=p.customer.customer_code,
            mobile_number=p.customer.mobile_number,
            booking_id=p.booking_id,
            booking_reference=booking_ref,
            booking_participant_id=p.booking_participant_id,
            playing_session_id=p.playing_session_id,
            session_code=session_code,
            customer_membership_id=p.customer_membership_id,
            invoice_id=p.invoice_id,
            invoice_number=inv_num,
            amount=p.amount,
            transaction_type=p.transaction_type,
            payment_method=p.payment_method,
            payment_status=p.payment_status,
            upi_transaction_ref=p.upi_transaction_ref,
            upi_verified=p.upi_verified,
            upi_verified_by=p.upi_verified_by,
            upi_verified_by_name=p.verifier.full_name if p.verifier else None,
            upi_verified_at=p.upi_verified_at,
            collected_by=p.collected_by,
            collected_by_name=p.collector.full_name if p.collector else None,
            collected_at=p.collected_at,
            refund_amount=p.refund_amount,
            refund_reason=p.refund_reason,
            refunded_at=p.refunded_at,
            notes=p.notes,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )

    def _to_invoice_read(self, inv: Invoice) -> InvoiceRead:
        return InvoiceRead(
            id=inv.id,
            invoice_number=inv.invoice_number,
            customer_id=inv.customer_id,
            customer_name=inv.customer_name_snapshot,
            customer_mobile=inv.customer_mobile_snapshot,
            booking_id=inv.booking_id,
            playing_session_id=inv.playing_session_id,
            customer_membership_id=inv.customer_membership_id,
            sport_id=inv.sport_id,
            sport_name=inv.sport_name_snapshot,
            subtotal_amount=inv.subtotal_amount,
            discount_amount=inv.discount_amount,
            total_amount=inv.total_amount,
            paid_amount=inv.paid_amount,
            balance_due=inv.balance_due,
            invoice_status=inv.invoice_status,
            issued_at=inv.issued_at,
            notes=inv.notes,
            items=[
                InvoiceItemRead(
                    id=item.id,
                    item_type=item.item_type,
                    description=item.description,
                    duration_minutes=item.duration_minutes,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                )
                for item in inv.items
            ],
        )

    @staticmethod
    def _refresh_participant_and_booking_totals(booking: Booking) -> None:
        active_parts = [p for p in booking.participants if p.participant_status != "CANCELLED"]
        for part in active_parts:
            part_paid = part.paid_amount if part.paid_amount is not None else Decimal("0.00")
            part.paid_amount = part_paid
            if part_paid >= part.unit_price and part.unit_price > Decimal("0.00"):
                part.payment_status = "PAID"
            elif part_paid > Decimal("0.00"):
                part.payment_status = "PARTIALLY_PAID"
            else:
                part.payment_status = "PENDING"

        total_paid = sum(((p.paid_amount or Decimal("0.00")) for p in active_parts), Decimal("0.00")).quantize(
            Decimal("0.01")
        )
        booking.paid_amount = min(total_paid, booking.total_amount).quantize(Decimal("0.01"))
        if booking.paid_amount >= booking.total_amount and booking.total_amount > Decimal("0.00"):
            booking.payment_status = "PAID"
        elif booking.paid_amount > Decimal("0.00"):
            booking.payment_status = "PARTIALLY_PAID"
        else:
            booking.payment_status = "PENDING"

    def _apply_paid_settlement_to_links(self, payment: Payment, actor: User, now_utc: datetime) -> None:
        # Overtime / additional session charges settle against playing_session only, never booking total_amount
        if payment.playing_session_id is not None:
            return

        if payment.booking_participant_id is not None:
            part = self.db.get(BookingParticipant, payment.booking_participant_id)
            if part is not None:
                part.paid_amount = (part.paid_amount + payment.amount).quantize(Decimal("0.01"))
                bk = self.db.get(Booking, part.booking_id)
                if bk is not None:
                    self._refresh_participant_and_booking_totals(bk)
        elif payment.booking_id is not None:
            bk = self.db.get(Booking, payment.booking_id)
            if bk is not None:
                # Allocate unlinked booking payment across unpaid participants (payer customer first)
                remaining_to_allocate = payment.amount
                ordered_parts = sorted(
                    [p for p in bk.participants if p.participant_status != "CANCELLED"],
                    key=lambda p: (0 if p.customer_id == payment.customer_id else 1, p.created_at),
                )
                for part in ordered_parts:
                    if remaining_to_allocate <= Decimal("0.00"):
                        break
                    part_due = max(Decimal("0.00"), part.unit_price - part.paid_amount).quantize(Decimal("0.01"))
                    if part_due <= Decimal("0.00"):
                        continue
                    alloc = min(remaining_to_allocate, part_due)
                    part.paid_amount = (part.paid_amount + alloc).quantize(Decimal("0.01"))
                    remaining_to_allocate = (remaining_to_allocate - alloc).quantize(Decimal("0.01"))
                self._refresh_participant_and_booking_totals(bk)

        if payment.invoice_id is not None:
            inv = self.repo.get_invoice_by_id(payment.invoice_id, for_update=True)
            if inv is not None:
                inv.paid_amount = (inv.paid_amount + payment.amount).quantize(Decimal("0.01"))
                inv.balance_due = max(Decimal("0.00"), inv.total_amount - inv.paid_amount).quantize(
                    Decimal("0.01")
                )
                inv.invoice_status = "PAID" if inv.balance_due == Decimal("0.00") else "PARTIALLY_PAID"

        if payment.customer_membership_id is not None:
            mem = self.membership_repo.get_membership_by_id(
                payment.customer_membership_id, for_update=True
            )
            if mem is not None:
                paid_sum = sum(
                    (
                        p.amount
                        for p in self.db.scalars(
                            select(Payment).where(
                                Payment.customer_membership_id == mem.id,
                                Payment.payment_status == "PAID",
                            )
                        ).all()
                    ),
                    Decimal("0.00"),
                )
                if paid_sum >= mem.plan_price_snapshot:
                    mem.payment_status = "PAID"
                    if mem.status == "PENDING_PAYMENT":
                        mem.status = "ACTIVE"
                        has_credit = any(
                            tx.transaction_type == "CREDIT_PURCHASE" for tx in mem.transactions
                        )
                        if not has_credit:
                            self.db.add(
                                MembershipTransaction(
                                    customer_membership_id=mem.id,
                                    transaction_type="CREDIT_PURCHASE",
                                    minutes_delta=mem.total_minutes,
                                    balance_before_minutes=0,
                                    balance_after_minutes=mem.remaining_minutes,
                                    seconds_delta=mem.total_seconds,
                                    balance_before_seconds=0,
                                    balance_after_seconds=mem.remaining_seconds,
                                    actual_seconds_delta=mem.total_seconds,
                                    grace_seconds_delta=0,
                                    grace_balance_before_seconds=0,
                                    grace_balance_after_seconds=0,
                                    notes=f"Activated after payment verification ({payment.receipt_number})",
                                    created_by=actor.id,
                                    created_at=now_utc,
                                )
                            )
                        has_grace_credit = any(
                            tx.transaction_type == "CREDIT_GRACE" for tx in mem.transactions
                        )
                        if (mem.grace_total_seconds or 0) > 0 and not has_grace_credit:
                            self.db.add(
                                MembershipTransaction(
                                    customer_membership_id=mem.id,
                                    transaction_type="CREDIT_GRACE",
                                    minutes_delta=0,
                                    balance_before_minutes=mem.remaining_minutes,
                                    balance_after_minutes=mem.remaining_minutes,
                                    seconds_delta=mem.grace_total_seconds,
                                    balance_before_seconds=mem.remaining_seconds,
                                    balance_after_seconds=mem.remaining_seconds,
                                    actual_seconds_delta=0,
                                    grace_seconds_delta=mem.grace_total_seconds,
                                    grace_balance_before_seconds=0,
                                    grace_balance_after_seconds=mem.grace_remaining_seconds,
                                    notes=f"Additional complimentary grace hours activated ({payment.receipt_number})",
                                    created_by=actor.id,
                                    created_at=now_utc,
                                )
                            )
                elif paid_sum > Decimal("0.00"):
                    mem.payment_status = "PARTIALLY_PAID"

    def _validate_payable_targets(self, payload: PaymentCreate) -> None:
        if payload.playing_session_id is not None:
            sess = self.db.get(PlayingSession, payload.playing_session_id)
            if sess is None:
                raise HTTPException(status_code=404, detail="Playing session not found.")
            if sess.additional_charge <= Decimal("0.00"):
                raise HTTPException(
                    status_code=400,
                    detail="This playing session has no additional or overtime charges due.",
                )
            already_paid = sum(
                (
                    p.amount
                    for p in self.db.scalars(
                        select(Payment).where(
                            Payment.playing_session_id == sess.id,
                            Payment.payment_status == "PAID",
                        )
                    ).all()
                ),
                Decimal("0.00"),
            ).quantize(Decimal("0.01"))
            remaining_session_due = (sess.additional_charge - already_paid).quantize(Decimal("0.01"))
            if remaining_session_due <= Decimal("0.00"):
                raise HTTPException(
                    status_code=409,
                    detail="Additional session charges are already fully paid.",
                )
            if payload.amount > remaining_session_due:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Payment amount ({payload.amount}) exceeds additional session charges due "
                        f"({remaining_session_due})."
                    ),
                )
            return

        if payload.booking_participant_id is not None:
            part = self.db.get(BookingParticipant, payload.booking_participant_id)
            if part is None:
                raise HTTPException(status_code=404, detail="Booking participant not found.")
            if payload.booking_id is None:
                payload.booking_id = part.booking_id
            elif payload.booking_id != part.booking_id:
                raise HTTPException(
                    status_code=400,
                    detail="booking_participant_id does not belong to the specified booking_id.",
                )
            part_remaining = (part.unit_price - part.paid_amount).quantize(Decimal("0.01"))
            if part_remaining <= Decimal("0.00"):
                raise HTTPException(status_code=409, detail="Participant booking share is already fully paid.")
            if payload.amount > part_remaining:
                raise HTTPException(
                    status_code=400,
                    detail=f"Payment amount ({payload.amount}) exceeds participant balance due ({part_remaining}).",
                )

        if payload.booking_id is not None:
            bk = self.db.get(Booking, payload.booking_id)
            if bk is None:
                raise HTTPException(status_code=404, detail="Booking not found.")
            if bk.booking_status == "CANCELLED":
                raise HTTPException(status_code=400, detail="Cannot collect payment for a cancelled booking.")
            remaining = (bk.total_amount - bk.paid_amount).quantize(Decimal("0.01"))
            if remaining <= Decimal("0.00"):
                raise HTTPException(status_code=409, detail="Booking is already fully paid.")
            if payload.amount > remaining:
                raise HTTPException(
                    status_code=400,
                    detail=f"Payment amount ({payload.amount}) exceeds remaining booking balance ({remaining}).",
                )

        if payload.invoice_id is not None:
            inv = self.db.get(Invoice, payload.invoice_id)
            if inv is None:
                raise HTTPException(status_code=404, detail="Invoice not found.")
            if inv.invoice_status == "VOID":
                raise HTTPException(status_code=400, detail="Cannot pay a VOID invoice.")
            if inv.balance_due <= Decimal("0.00"):
                raise HTTPException(status_code=409, detail="Invoice is already fully paid.")
            if payload.amount > inv.balance_due:
                raise HTTPException(
                    status_code=400,
                    detail=f"Payment amount ({payload.amount}) exceeds invoice balance due ({inv.balance_due}).",
                )

        if payload.customer_membership_id is not None:
            mem = self.db.get(CustomerMembership, payload.customer_membership_id)
            if mem is None:
                raise HTTPException(status_code=404, detail="Customer membership not found.")
            if mem.payment_status == "PAID":
                raise HTTPException(status_code=409, detail="Membership is already fully paid.")

    def _resolve_transaction_type(self, payload: PaymentCreate) -> str:
        """Resolve and validate canonical transaction_type using linked references."""
        if payload.customer_membership_id is not None:
            if payload.transaction_type is not None and payload.transaction_type not in (
                "MEMBERSHIP_PURCHASE",
                "MEMBERSHIP_RENEWAL",
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Payments linked to a membership must use MEMBERSHIP_PURCHASE or MEMBERSHIP_RENEWAL.",
                )
            if payload.transaction_type is not None:
                return payload.transaction_type
            mem = self.db.get(CustomerMembership, payload.customer_membership_id)
            if mem is not None:
                prior = self.db.scalar(
                    select(CustomerMembership.id).where(
                        CustomerMembership.customer_id == mem.customer_id,
                        CustomerMembership.sport_id == mem.sport_id,
                        CustomerMembership.id != mem.id,
                        CustomerMembership.status != "CANCELLED",
                    )
                )
                if prior is not None:
                    return "MEMBERSHIP_RENEWAL"
            return "MEMBERSHIP_PURCHASE"

        if payload.playing_session_id is not None:
            if payload.transaction_type is not None and payload.transaction_type not in (
                "SESSION_EXTRA_CHARGE",
                "OVERTIME",
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Payments linked to a playing session extra charge must use SESSION_EXTRA_CHARGE or OVERTIME.",
                )
            if payload.transaction_type is not None:
                return payload.transaction_type
            sess = self.db.get(PlayingSession, payload.playing_session_id)
            if sess is not None and sess.overtime_minutes > 0:
                return "OVERTIME"
            return "SESSION_EXTRA_CHARGE"

        if payload.booking_id is not None or payload.booking_participant_id is not None:
            if payload.transaction_type is not None and payload.transaction_type != "BOOKING_PAYMENT":
                raise HTTPException(
                    status_code=400,
                    detail="Payments linked to a booking must use BOOKING_PAYMENT.",
                )
            return "BOOKING_PAYMENT"

        if payload.invoice_id is not None:
            if payload.transaction_type is not None:
                return payload.transaction_type
            inv = self.repo.get_invoice_by_id(payload.invoice_id)
            if inv is not None:
                if inv.customer_membership_id is not None or any(
                    it.item_type == "MEMBERSHIP" for it in inv.items
                ):
                    return "MEMBERSHIP_PURCHASE"
                if inv.playing_session_id is not None or any(
                    it.item_type == "OVERTIME" for it in inv.items
                ):
                    return "OVERTIME"
            return "BOOKING_PAYMENT"

        return payload.transaction_type or "BOOKING_PAYMENT"

    def create_payment(
        self,
        *,
        payload: PaymentCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        commit: bool = True,
    ) -> PaymentRead:
        """Record a counter Cash or UPI payment inside an atomic transaction."""
        now_utc = datetime.now(timezone.utc)
        customer = self.db.get(Customer, payload.customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found.")

        if payload.idempotency_key:
            dup_key = self.db.scalar(
                select(Payment).where(Payment.idempotency_key == payload.idempotency_key.strip())
            )
            if dup_key is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Duplicate payment request blocked (already recorded as {dup_key.receipt_number}).",
                )

        if payload.upi_transaction_ref and payload.upi_transaction_ref.strip():
            dup_upi = self.db.scalar(
                select(Payment).where(
                    Payment.upi_transaction_ref == payload.upi_transaction_ref.strip(),
                    Payment.payment_status.in_(["PAID", "PENDING"]),
                )
            )
            if dup_upi is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Duplicate UPI transaction reference '{payload.upi_transaction_ref}' already recorded.",
                )

        self._validate_payable_targets(payload)

        if payload.payment_method == "CASH":
            payment_status = "PAID"
            upi_verified = False
        else:
            upi_confirmed = (
                payload.confirm_upi_received
                if payload.confirm_upi_received is not None
                else payload.verify_now
            )
            if upi_confirmed:
                payment_status = "PAID"
                upi_verified = True
            else:
                payment_status = "PENDING"
                upi_verified = False

        tx_type = self._resolve_transaction_type(payload)

        seq = self.repo.next_payment_sequence(now_utc.astimezone(IST_TZ).year)
        receipt_number = f"PAY-{now_utc.astimezone(IST_TZ).year}-{seq:06d}"

        cleaned_upi_ref = (
            payload.upi_transaction_ref.strip()
            if payload.upi_transaction_ref and payload.upi_transaction_ref.strip()
            else None
        )

        payment = Payment(
            receipt_number=receipt_number,
            idempotency_key=payload.idempotency_key.strip() if payload.idempotency_key else None,
            customer_id=customer.id,
            booking_id=payload.booking_id,
            booking_participant_id=payload.booking_participant_id,
            playing_session_id=payload.playing_session_id,
            customer_membership_id=payload.customer_membership_id,
            invoice_id=payload.invoice_id,
            amount=payload.amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            transaction_type=tx_type,
            payment_method=payload.payment_method,
            payment_status=payment_status,
            upi_transaction_ref=cleaned_upi_ref,
            upi_verified=upi_verified,
            upi_verified_by=actor.id if upi_verified else None,
            upi_verified_at=now_utc if upi_verified else None,
            collected_by=actor.id,
            collected_at=now_utc,
            notes=payload.notes.strip() if payload.notes else None,
        )
        self.db.add(payment)
        self.db.flush()

        if payment_status == "PAID":
            self._apply_paid_settlement_to_links(payment, actor, now_utc)

        self.audit.create(
            action="PAYMENT_CREATED",
            resource_type="payment",
            resource_id=str(payment.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "receipt_number": payment.receipt_number,
                "method": payment.payment_method,
                "status": payment.payment_status,
                "amount": str(payment.amount),
                "booking_id": str(payment.booking_id) if payment.booking_id else None,
                "booking_participant_id": (
                    str(payment.booking_participant_id) if payment.booking_participant_id else None
                ),
                "playing_session_id": (
                    str(payment.playing_session_id) if payment.playing_session_id else None
                ),
            },
        )
        if not commit:
            self.db.flush()
            return self._to_payment_read(payment)
        self.db.commit()
        loaded = self.repo.get_payment_by_id(payment.id)
        result = self._to_payment_read(loaded or payment)
        if payment.payment_status == "PAID":
            try:
                from app.services.notification_service import NotificationService

                NotificationService(self.db).dispatch_event_channels(
                    event_type="PAYMENT_CONFIRMATION",
                    customer_id=customer.id,
                    recipient_phone=customer.mobile_number,
                    variables={
                        "customer_name": customer.full_name,
                        "payment_amount": str(payment.amount),
                        "payment_method": payment.payment_method,
                        "receipt_number": payment.receipt_number,
                    },
                    idempotency_prefix=f"payment_confirm:{payment.id}",
                    payment_id=payment.id,
                    booking_id=payment.booking_id,
                    customer_membership_id=payment.customer_membership_id,
                    invoice_id=payment.invoice_id,
                )
            except Exception:
                pass
        return result

    def verify_payment(
        self,
        *,
        payment_id: uuid.UUID,
        payload: PaymentVerifyRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PaymentRead:
        """Explicitly verify a pending UPI payment before marking it PAID."""
        now_utc = datetime.now(timezone.utc)
        payment = self.repo.get_payment_by_id(payment_id, for_update=True)
        if payment is None:
            raise HTTPException(status_code=404, detail="Payment not found.")
        if payment.payment_status == "PAID":
            raise HTTPException(status_code=409, detail="Payment is already verified and PAID.")
        if payment.payment_status not in ("PENDING", "PARTIALLY_PAID"):
            raise HTTPException(
                status_code=400,
                detail=f"Cannot verify payment in status {payment.payment_status}.",
            )

        ref = (
            payload.upi_transaction_ref.strip()
            if payload.upi_transaction_ref and payload.upi_transaction_ref.strip()
            else None
        )
        if ref is not None:
            dup_upi = self.db.scalar(
                select(Payment).where(
                    Payment.upi_transaction_ref == ref,
                    Payment.id != payment.id,
                    Payment.payment_status.in_(["PAID", "PENDING"]),
                )
            )
            if dup_upi is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"UPI transaction reference '{ref}' is already assigned to {dup_upi.receipt_number}.",
                )

        if ref is not None:
            payment.upi_transaction_ref = ref
        payment.upi_verified = True
        payment.upi_verified_by = actor.id
        payment.upi_verified_at = now_utc
        payment.payment_status = "PAID"
        if payload.notes:
            payment.notes = f"{payment.notes}\n{payload.notes.strip()}".strip() if payment.notes else payload.notes.strip()

        self.db.flush()
        self._apply_paid_settlement_to_links(payment, actor, now_utc)

        self.audit.create(
            action="PAYMENT_UPI_VERIFIED",
            resource_type="payment",
            resource_id=str(payment.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"receipt_number": payment.receipt_number, "upi_transaction_ref": ref},
        )
        self.db.commit()
        loaded = self.repo.get_payment_by_id(payment.id)
        result = self._to_payment_read(loaded or payment)
        if payment.payment_status == "PAID":
            try:
                from app.services.notification_service import NotificationService

                cust_obj = (loaded.customer if loaded else None) or self.db.get(Customer, payment.customer_id)
                if cust_obj:
                    NotificationService(self.db).dispatch_event_channels(
                        event_type="PAYMENT_CONFIRMATION",
                        customer_id=payment.customer_id,
                        recipient_phone=cust_obj.mobile_number,
                        variables={
                            "customer_name": cust_obj.full_name,
                            "payment_amount": str(payment.amount),
                            "payment_method": payment.payment_method,
                            "receipt_number": payment.receipt_number,
                        },
                        idempotency_prefix=f"payment_confirm:{payment.id}",
                        payment_id=payment.id,
                        booking_id=payment.booking_id,
                        customer_membership_id=payment.customer_membership_id,
                        invoice_id=payment.invoice_id,
                    )
                    if payment.customer_membership_id:
                        mem_obj = self.membership_repo.get_membership_by_id(payment.customer_membership_id)
                        if mem_obj and mem_obj.status == "ACTIVE":
                            total_rem_mins = (
                                mem_obj.remaining_seconds + (mem_obj.grace_remaining_seconds or 0)
                            ) // 60
                            rem_hrs = f"{total_rem_mins // 60}h {total_rem_mins % 60}m"
                            NotificationService(self.db).dispatch_event_channels(
                                event_type="MEMBERSHIP_PURCHASE",
                                customer_id=cust_obj.id,
                                recipient_phone=cust_obj.mobile_number,
                                variables={
                                    "customer_name": cust_obj.full_name,
                                    "plan_name": mem_obj.plan_name_snapshot,
                                    "sport_name": mem_obj.sport.name if mem_obj.sport else "",
                                    "membership_expiry": mem_obj.expiry_date.isoformat(),
                                    "remaining_hours": rem_hrs,
                                },
                                idempotency_prefix=f"membership_purchase:{mem_obj.id}",
                                customer_membership_id=mem_obj.id,
                            )
            except Exception:
                pass
        return result

    def refund_payment(
        self,
        *,
        payment_id: uuid.UUID,
        payload: PaymentRefundRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PaymentRead:
        """Process a payment refund with mandatory reason and immutable audit entry."""
        now_utc = datetime.now(timezone.utc)
        payment = self.repo.get_payment_by_id(payment_id, for_update=True)
        if payment is None:
            raise HTTPException(status_code=404, detail="Payment not found.")
        if payment.payment_status != "PAID":
            raise HTTPException(
                status_code=400,
                detail="Only PAID payments can be refunded.",
            )
        refund_amt = (payload.refund_amount or payment.amount).quantize(Decimal("0.01"))
        if refund_amt > payment.amount:
            raise HTTPException(
                status_code=400,
                detail="Refund amount cannot exceed original paid amount.",
            )

        payment.refund_amount = refund_amt
        payment.refund_reason = payload.reason.strip()
        payment.refunded_by = actor.id
        payment.refunded_at = now_utc
        payment.payment_status = "REFUNDED"

        if payment.booking_participant_id and not payment.playing_session_id:
            part = self.db.get(BookingParticipant, payment.booking_participant_id)
            if part:
                part.paid_amount = max(Decimal("0.00"), part.paid_amount - refund_amt).quantize(Decimal("0.01"))
                bk = self.db.get(Booking, part.booking_id)
                if bk:
                    self._refresh_participant_and_booking_totals(bk)
        elif payment.booking_id and not payment.playing_session_id:
            bk = self.db.get(Booking, payment.booking_id)
            if bk:
                rem_rev = refund_amt
                for part in reversed(bk.participants):
                    if rem_rev <= Decimal("0.00"):
                        break
                    ded = min(rem_rev, part.paid_amount)
                    part.paid_amount = (part.paid_amount - ded).quantize(Decimal("0.01"))
                    rem_rev = (rem_rev - ded).quantize(Decimal("0.01"))
                self._refresh_participant_and_booking_totals(bk)
                if bk.paid_amount == Decimal("0.00"):
                    bk.payment_status = "REFUNDED"

        if payment.invoice_id:
            inv = self.repo.get_invoice_by_id(payment.invoice_id, for_update=True)
            if inv:
                inv.paid_amount = max(Decimal("0.00"), inv.paid_amount - refund_amt).quantize(Decimal("0.01"))
                inv.balance_due = max(Decimal("0.00"), inv.total_amount - inv.paid_amount).quantize(Decimal("0.01"))
                inv.invoice_status = "ISSUED" if inv.paid_amount == Decimal("0.00") else "PARTIALLY_PAID"

        if payment.customer_membership_id:
            mem = self.membership_repo.get_membership_by_id(
                payment.customer_membership_id, for_update=True
            )
            if mem:
                mem.payment_status = "REFUNDED"
                if mem.status == "ACTIVE":
                    mem.status = "CANCELLED"

        self.audit.create(
            action="PAYMENT_REFUNDED",
            resource_type="payment",
            resource_id=str(payment.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "receipt_number": payment.receipt_number,
                "refund_amount": str(refund_amt),
                "reason": payment.refund_reason,
            },
        )
        self.db.commit()
        loaded = self.repo.get_payment_by_id(payment.id)
        return self._to_payment_read(loaded or payment)

    def list_payments(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        booking_id: Optional[uuid.UUID] = None,
        payment_method: Optional[str] = None,
        payment_status: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[PaymentRead]:
        dt_from = (
            datetime(date_from.year, date_from.month, date_from.day, 0, 0, 0, tzinfo=IST_TZ).astimezone(timezone.utc)
            if date_from
            else None
        )
        dt_to = (
            datetime(date_to.year, date_to.month, date_to.day, 23, 59, 59, tzinfo=IST_TZ).astimezone(timezone.utc)
            if date_to
            else None
        )
        rows = self.repo.list_payments(
            customer_id=customer_id,
            booking_id=booking_id,
            payment_method=payment_method,
            payment_status=payment_status,
            date_from=dt_from,
            date_to=dt_to,
            search=search,
            limit=limit,
            offset=offset,
        )
        booking_ids = {p.booking_id for p in rows if p.booking_id is not None}
        session_ids = {p.playing_session_id for p in rows if p.playing_session_id is not None}
        invoice_ids = {p.invoice_id for p in rows if p.invoice_id is not None}
        booking_refs = (
            {
                b.id: b.booking_reference
                for b in self.db.scalars(select(Booking).where(Booking.id.in_(booking_ids))).all()
            }
            if booking_ids
            else {}
        )
        session_codes = (
            {
                s.id: s.session_code
                for s in self.db.scalars(
                    select(PlayingSession).where(PlayingSession.id.in_(session_ids))
                ).all()
            }
            if session_ids
            else {}
        )
        invoice_numbers = (
            {
                i.id: i.invoice_number
                for i in self.db.scalars(select(Invoice).where(Invoice.id.in_(invoice_ids))).all()
            }
            if invoice_ids
            else {}
        )
        return [
            self._to_payment_read(
                p,
                booking_refs=booking_refs,
                session_codes=session_codes,
                invoice_numbers=invoice_numbers,
            )
            for p in rows
        ]

    def get_payment(self, payment_id: uuid.UUID) -> PaymentRead:
        p = self.repo.get_payment_by_id(payment_id)
        if p is None:
            raise HTTPException(status_code=404, detail="Payment not found.")
        return self._to_payment_read(p)

    def create_invoice(
        self,
        *,
        payload: InvoiceCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> InvoiceRead:
        """Generate an immutable-snapshot invoice for bookings, memberships, sessions, or fees."""
        now_utc = datetime.now(timezone.utc)
        customer = self.db.get(Customer, payload.customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found.")

        items: List[InvoiceItem] = []
        sport_id = payload.sport_id
        sport_name: Optional[str] = None
        already_paid = Decimal("0.00")

        if payload.booking_id is not None:
            bk = self.db.get(Booking, payload.booking_id)
            if bk is None:
                raise HTTPException(status_code=404, detail="Booking not found.")
            sport_id = bk.sport_id
            sport = self.db.get(Sport, bk.sport_id)
            sport_name = sport.name if sport else None
            already_paid += bk.paid_amount
            items.append(
                InvoiceItem(
                    item_type="BOOKING",
                    description=f"Booking {bk.booking_reference} ({bk.booking_type}, {bk.total_participants} player(s))",
                    duration_minutes=bk.total_allocated_minutes,
                    quantity=Decimal("1.00"),
                    unit_price=bk.total_amount,
                    line_total=bk.total_amount,
                )
            )

        if payload.customer_membership_id is not None:
            mem = self.membership_repo.get_membership_by_id(payload.customer_membership_id)
            if mem is None:
                raise HTTPException(status_code=404, detail="Customer membership not found.")
            sport_id = mem.sport_id
            sport_name = mem.sport.name if mem.sport else sport_name
            if mem.payment_status == "PAID":
                already_paid += mem.plan_price_snapshot
            items.append(
                InvoiceItem(
                    item_type="MEMBERSHIP",
                    description=f"Membership Plan: {mem.plan_name_snapshot}",
                    duration_minutes=mem.total_minutes,
                    quantity=Decimal("1.00"),
                    unit_price=mem.plan_price_snapshot,
                    line_total=mem.plan_price_snapshot,
                )
            )

        if payload.playing_session_id is not None:
            sess = self.db.get(PlayingSession, payload.playing_session_id)
            if sess is None:
                raise HTTPException(status_code=404, detail="Playing session not found.")
            sport_id = sess.sport_id
            sport = self.db.get(Sport, sess.sport_id)
            sport_name = sport.name if sport else sport_name
            already_paid += sum(
                (
                    p.amount
                    for p in self.db.scalars(
                        select(Payment).where(
                            Payment.playing_session_id == sess.id,
                            Payment.payment_status == "PAID",
                        )
                    ).all()
                ),
                Decimal("0.00"),
            )
            if sess.overtime_minutes > 0 or sess.additional_charge > Decimal("0.00"):
                items.append(
                    InvoiceItem(
                        item_type="OVERTIME",
                        description=f"Session {sess.session_code} Overtime ({sess.overtime_minutes} mins)",
                        duration_minutes=sess.overtime_minutes,
                        quantity=Decimal("1.00"),
                        unit_price=sess.additional_charge,
                        line_total=sess.additional_charge,
                    )
                )
            elif payload.booking_id is None:
                items.append(
                    InvoiceItem(
                        item_type="SESSION_USAGE",
                        description=f"Playing Session {sess.session_code} ({sess.consumed_minutes} mins)",
                        duration_minutes=sess.consumed_minutes,
                        quantity=Decimal("1.00"),
                        unit_price=Decimal("0.00"),
                        line_total=Decimal("0.00"),
                    )
                )

        if sport_id is not None and sport_name is None:
            sp = self.db.get(Sport, sport_id)
            sport_name = sp.name if sp else None

        for custom in payload.additional_items:
            line_total = (custom.quantity * custom.unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            items.append(
                InvoiceItem(
                    item_type=custom.item_type,
                    description=custom.description.strip(),
                    duration_minutes=custom.duration_minutes,
                    quantity=custom.quantity,
                    unit_price=custom.unit_price,
                    line_total=line_total,
                )
            )

        if not items:
            raise HTTPException(
                status_code=400,
                detail="Provide a booking, membership, session, or at least one additional fee item.",
            )

        subtotal = sum((i.line_total for i in items), Decimal("0.00")).quantize(Decimal("0.01"))
        if payload.discount_amount > subtotal:
            raise HTTPException(
                status_code=400,
                detail="Discount amount cannot exceed invoice subtotal.",
            )
        total = (subtotal - payload.discount_amount).quantize(Decimal("0.01"))
        paid_capped = min(already_paid, total).quantize(Decimal("0.01"))
        balance_due = max(Decimal("0.00"), total - paid_capped).quantize(Decimal("0.01"))
        inv_status = (
            "PAID"
            if balance_due == Decimal("0.00")
            else ("PARTIALLY_PAID" if paid_capped > Decimal("0.00") else "ISSUED")
        )

        seq = self.repo.next_invoice_sequence(now_utc.astimezone(IST_TZ).year)
        invoice_number = f"INV-{now_utc.astimezone(IST_TZ).year}-{seq:06d}"

        invoice = Invoice(
            invoice_number=invoice_number,
            customer_id=customer.id,
            booking_id=payload.booking_id,
            playing_session_id=payload.playing_session_id,
            customer_membership_id=payload.customer_membership_id,
            sport_id=sport_id,
            customer_name_snapshot=customer.full_name,
            customer_mobile_snapshot=customer.mobile_number,
            sport_name_snapshot=sport_name,
            subtotal_amount=subtotal,
            discount_amount=payload.discount_amount.quantize(Decimal("0.01")),
            total_amount=total,
            paid_amount=paid_capped,
            balance_due=balance_due,
            invoice_status=inv_status,
            issued_at=now_utc,
            issued_by=actor.id,
            notes=payload.notes.strip() if payload.notes else None,
            items=items,
        )
        self.db.add(invoice)
        self.db.flush()

        self.audit.create(
            action="INVOICE_GENERATED",
            resource_type="invoice",
            resource_id=str(invoice.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"invoice_number": invoice.invoice_number, "total_amount": str(invoice.total_amount)},
        )
        self.db.commit()
        loaded = self.repo.get_invoice_by_id(invoice.id)
        result = self._to_invoice_read(loaded or invoice)
        try:
            from app.services.notification_service import NotificationService

            NotificationService(self.db).dispatch_event_channels(
                event_type="INVOICE_NOTIFICATION",
                customer_id=customer.id,
                recipient_phone=customer.mobile_number,
                variables={
                    "customer_name": customer.full_name,
                    "invoice_number": invoice.invoice_number,
                    "invoice_total": str(invoice.total_amount),
                    "balance_due": str(invoice.balance_due),
                },
                idempotency_prefix=f"invoice_issued:{invoice.id}",
                invoice_id=invoice.id,
                booking_id=invoice.booking_id,
                customer_membership_id=invoice.customer_membership_id,
            )
        except Exception:
            pass
        return result

    def list_invoices(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        invoice_status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[InvoiceRead]:
        rows = self.repo.list_invoices(
            customer_id=customer_id,
            invoice_status=invoice_status,
            search=search,
            limit=limit,
            offset=offset,
        )
        return [self._to_invoice_read(i) for i in rows]

    def get_invoice(self, invoice_id: uuid.UUID) -> InvoiceRead:
        inv = self.repo.get_invoice_by_id(invoice_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="Invoice not found.")
        return self._to_invoice_read(inv)

    def render_printable_invoice_html(self, invoice_id: uuid.UUID) -> str:
        inv = self.get_invoice(invoice_id)
        issued_ist = inv.issued_at.astimezone(IST_TZ).strftime("%d %b %Y, %I:%M %p IST")
        rows_html = "".join(
            f"""
            <tr>
              <td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(item.item_type)}</td>
              <td style="padding:10px;border-bottom:1px solid #e2e8f0;">{escape(item.description)}</td>
              <td style="padding:10px;border-bottom:1px solid #e2e8f0;text-align:right;">{item.duration_minutes or '-'}</td>
              <td style="padding:10px;border-bottom:1px solid #e2e8f0;text-align:right;">₹{item.unit_price:.2f}</td>
              <td style="padding:10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:600;">₹{item.line_total:.2f}</td>
            </tr>
            """
            for item in inv.items
        )
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Invoice {escape(inv.invoice_number)}</title>
  <style>
    body {{ font-family: Inter, Arial, sans-serif; color: #0f172a; margin: 32px; background: #fff; }}
    .header {{ display:flex; justify-content:space-between; border-bottom:2px solid #4f46e5; padding-bottom:16px; margin-bottom:24px; }}
    .badge {{ display:inline-block; padding:4px 10px; border-radius:999px; background:#eef2ff; color:#3730a3; font-size:12px; font-weight:700; }}
    table {{ width:100%; border-collapse:collapse; margin-top:20px; font-size:14px; }}
    th {{ background:#f8fafc; text-align:left; padding:10px; border-bottom:1px solid #cbd5e1; font-size:12px; text-transform:uppercase; color:#475569; }}
    .totals {{ margin-top:24px; margin-left:auto; width:320px; font-size:14px; }}
    .totals div {{ display:flex; justify-content:space-between; padding:6px 0; }}
    .grand {{ border-top:2px solid #0f172a; font-size:16px; font-weight:700; margin-top:6px; padding-top:10px !important; }}
    @media print {{ .no-print {{ display:none; }} }}
  </style>
</head>
<body>
  <div class="header">
    <div>
      <h1 style="margin:0;font-size:22px;">The King Elite Arena</h1>
      <p style="margin:4px 0 0;color:#64748b;font-size:13px;">Badminton &amp; Pickleball Shared Sports Facility</p>
    </div>
    <div style="text-align:right;">
      <div style="font-size:18px;font-weight:700;">{escape(inv.invoice_number)}</div>
      <div style="font-size:12px;color:#64748b;margin-top:4px;">{escape(issued_ist)}</div>
      <div style="margin-top:6px;"><span class="badge">{escape(inv.invoice_status)}</span></div>
    </div>
  </div>
  <div style="display:flex;justify-content:space-between;font-size:14px;">
    <div>
      <strong>Billed To:</strong><br/>
      {escape(inv.customer_name)}<br/>
      Mobile: {escape(inv.customer_mobile)}
    </div>
    <div style="text-align:right;">
      <strong>Sport:</strong> {escape(inv.sport_name or 'Facility Services')}<br/>
      <button class="no-print" onclick="window.print()" style="margin-top:8px;padding:6px 14px;background:#4f46e5;color:#fff;border:none;border-radius:8px;cursor:pointer;">Print Invoice</button>
    </div>
  </div>
  <table>
    <thead>
      <tr>
        <th>Category</th>
        <th>Description</th>
        <th style="text-align:right;">Mins</th>
        <th style="text-align:right;">Unit Price</th>
        <th style="text-align:right;">Line Total</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
  <div class="totals">
    <div><span>Subtotal</span><span>₹{inv.subtotal_amount:.2f}</span></div>
    <div><span>Discount</span><span>- ₹{inv.discount_amount:.2f}</span></div>
    <div class="grand"><span>Total</span><span>₹{inv.total_amount:.2f}</span></div>
    <div><span>Paid</span><span>₹{inv.paid_amount:.2f}</span></div>
    <div><span>Balance Due</span><span>₹{inv.balance_due:.2f}</span></div>
  </div>
</body>
</html>"""

    def _resolve_payment_sport_name(self, payment: Payment, sports_by_id: Dict[uuid.UUID, str]) -> str:
        if payment.customer_membership_id:
            mem = self.db.get(CustomerMembership, payment.customer_membership_id)
            if mem and mem.sport_id in sports_by_id:
                return sports_by_id[mem.sport_id]
        if payment.booking_id:
            bk = self.db.get(Booking, payment.booking_id)
            if bk and bk.sport_id in sports_by_id:
                return sports_by_id[bk.sport_id]
        if payment.playing_session_id:
            sess = self.db.get(PlayingSession, payment.playing_session_id)
            if sess and sess.sport_id in sports_by_id:
                return sports_by_id[sess.sport_id]
        if payment.invoice_id:
            inv = self.db.get(Invoice, payment.invoice_id)
            if inv and inv.sport_id and inv.sport_id in sports_by_id:
                return sports_by_id[inv.sport_id]
        return "General / Unlinked"

    def _classify_payment_category(self, payment: Payment) -> tuple[str, str]:
        """Classify settled payment using linked transaction_type and FK references only."""
        tx_type = (payment.transaction_type or "").upper()
        if tx_type in ("MEMBERSHIP_PURCHASE", "MEMBERSHIP_RENEWAL") or payment.customer_membership_id is not None:
            sub = tx_type if tx_type in ("MEMBERSHIP_PURCHASE", "MEMBERSHIP_RENEWAL") else "MEMBERSHIP_PURCHASE"
            return "MEMBERSHIP", sub
        if tx_type in ("SESSION_EXTRA_CHARGE", "OVERTIME") or payment.playing_session_id is not None:
            sub = "OVERTIME" if tx_type == "OVERTIME" else "SESSION_EXTRA_CHARGE"
            return "BOOKING", sub
        if (
            payment.invoice_id is not None
            and payment.booking_id is None
            and payment.booking_participant_id is None
        ):
            inv = self.repo.get_invoice_by_id(payment.invoice_id)
            if inv is not None:
                if inv.customer_membership_id is not None or any(
                    it.item_type == "MEMBERSHIP" for it in inv.items
                ):
                    return "MEMBERSHIP", "MEMBERSHIP_PURCHASE"
                if inv.playing_session_id is not None or any(
                    it.item_type == "OVERTIME" for it in inv.items
                ):
                    return "BOOKING", "OVERTIME"
        return "BOOKING", "BOOKING_PAYMENT"

    @staticmethod
    def _resolve_period_bounds(
        period: Optional[str],
        date_from: Optional[date],
        date_to: Optional[date],
    ) -> tuple[Optional[date], Optional[date]]:
        if date_from is not None or date_to is not None:
            return date_from, date_to
        today_ist = datetime.now(IST_TZ).date()
        if period == "today":
            return today_ist, today_ist
        if period == "week":
            return today_ist - timedelta(days=today_ist.weekday()), today_ist
        if period == "month":
            return today_ist.replace(day=1), today_ist
        return None, None

    def get_revenue_report(
        self,
        *,
        period: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        sport_id: Optional[uuid.UUID] = None,
        payment_method: Optional[str] = None,
        payment_status: Optional[str] = None,
    ) -> RevenueReportResponse:
        resolved_from, resolved_to = self._resolve_period_bounds(period, date_from, date_to)
        dt_from = (
            datetime(
                resolved_from.year,
                resolved_from.month,
                resolved_from.day,
                0,
                0,
                0,
                0,
                tzinfo=IST_TZ,
            ).astimezone(timezone.utc)
            if resolved_from
            else None
        )
        dt_to = (
            datetime(
                resolved_to.year,
                resolved_to.month,
                resolved_to.day,
                23,
                59,
                59,
                999999,
                tzinfo=IST_TZ,
            ).astimezone(timezone.utc)
            if resolved_to
            else None
        )
        payments = self.repo.list_payments(
            payment_method=payment_method,
            payment_status=payment_status,
            date_from=dt_from,
            date_to=dt_to,
            limit=100000,
        )
        sports_by_id = {s.id: s.name for s in self.db.scalars(select(Sport)).all()}

        # Track per-booking pending UPI & per-session settled/pending totals so outstanding balances never double-count
        pending_upi_by_booking: Dict[uuid.UUID, Decimal] = {}
        pending_upi_by_session: Dict[uuid.UUID, Decimal] = {}
        paid_by_session: Dict[uuid.UUID, Decimal] = {}
        all_link_rows = self.db.scalars(
            select(Payment).where(
                or_(Payment.booking_id.is_not(None), Payment.playing_session_id.is_not(None))
            )
        ).all()
        for lp in all_link_rows:
            if lp.playing_session_id is not None:
                if lp.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED"):
                    net_lp = max(Decimal("0.00"), lp.amount - (lp.refund_amount or Decimal("0.00")))
                    paid_by_session[lp.playing_session_id] = (
                        paid_by_session.get(lp.playing_session_id, Decimal("0.00")) + net_lp
                    )
                elif lp.payment_status == "PENDING":
                    pending_upi_by_session[lp.playing_session_id] = (
                        pending_upi_by_session.get(lp.playing_session_id, Decimal("0.00")) + lp.amount
                    )
            elif lp.booking_id is not None and lp.payment_status == "PENDING":
                pending_upi_by_booking[lp.booking_id] = (
                    pending_upi_by_booking.get(lp.booking_id, Decimal("0.00")) + lp.amount
                )

        total_rev = Decimal("0.00")
        cash_rev = Decimal("0.00")
        upi_rev = Decimal("0.00")
        mem_rev = Decimal("0.00")
        mem_cash = Decimal("0.00")
        mem_upi = Decimal("0.00")
        mem_tx_count = 0
        bk_rev = Decimal("0.00")
        bk_cash = Decimal("0.00")
        bk_upi = Decimal("0.00")
        bk_initial_rev = Decimal("0.00")
        sess_ot_rev = Decimal("0.00")
        bk_tx_count = 0
        refunded_total = Decimal("0.00")
        pending_upi_amt = Decimal("0.00")
        pending_upi_count = 0

        by_sport_totals: Dict[str, Decimal] = {}
        by_sport_counts: Dict[str, int] = {}
        daily_map: Dict[str, Dict[str, Decimal]] = {}
        seen_payment_ids: set[uuid.UUID] = set()

        for p in payments:
            if p.id in seen_payment_ids:
                continue
            seen_payment_ids.add(p.id)

            resolved_sport = self._resolve_payment_sport_name(p, sports_by_id)
            if sport_id is not None and sports_by_id.get(sport_id) != resolved_sport:
                continue

            if p.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED"):
                refunded_amt = (p.refund_amount or Decimal("0.00")).quantize(Decimal("0.01"))
                if p.payment_status == "REFUNDED":
                    refunded_total += refunded_amt

                net_settled = max(Decimal("0.00"), p.amount - refunded_amt).quantize(Decimal("0.01"))
                if net_settled <= Decimal("0.00"):
                    continue

                category, sub_type = self._classify_payment_category(p)
                total_rev += net_settled
                if p.payment_method == "CASH":
                    cash_rev += net_settled
                else:
                    upi_rev += net_settled

                if category == "MEMBERSHIP":
                    mem_rev += net_settled
                    mem_tx_count += 1
                    if p.payment_method == "CASH":
                        mem_cash += net_settled
                    else:
                        mem_upi += net_settled
                else:
                    bk_rev += net_settled
                    bk_tx_count += 1
                    if p.payment_method == "CASH":
                        bk_cash += net_settled
                    else:
                        bk_upi += net_settled
                    if sub_type == "BOOKING_PAYMENT":
                        bk_initial_rev += net_settled
                    else:
                        sess_ot_rev += net_settled

                by_sport_totals[resolved_sport] = by_sport_totals.get(resolved_sport, Decimal("0.00")) + net_settled
                by_sport_counts[resolved_sport] = by_sport_counts.get(resolved_sport, 0) + 1

                day_key = p.collected_at.astimezone(IST_TZ).date().isoformat()
                if day_key not in daily_map:
                    daily_map[day_key] = {
                        "cash": Decimal("0.00"),
                        "upi": Decimal("0.00"),
                        "membership": Decimal("0.00"),
                        "booking": Decimal("0.00"),
                        "total": Decimal("0.00"),
                    }
                if p.payment_method == "CASH":
                    daily_map[day_key]["cash"] += net_settled
                else:
                    daily_map[day_key]["upi"] += net_settled
                if category == "MEMBERSHIP":
                    daily_map[day_key]["membership"] += net_settled
                else:
                    daily_map[day_key]["booking"] += net_settled
                daily_map[day_key]["total"] += net_settled
            elif p.payment_status == "PENDING":
                pending_upi_amt += p.amount
                pending_upi_count += 1

        outstanding_bk_amt = Decimal("0.00")
        outstanding_bk_count = 0
        unpaid_extra_amt = Decimal("0.00")
        unpaid_extra_count = 0

        if payment_method is None and payment_status in (None, "PENDING"):
            bk_stmt = select(Booking).where(
                Booking.booking_status != "CANCELLED",
                Booking.payment_status != "PAID",
            )
            if sport_id is not None:
                bk_stmt = bk_stmt.where(Booking.sport_id == sport_id)
            for bk in self.db.scalars(bk_stmt).all():
                if resolved_from or resolved_to:
                    bk_created_ist = bk.created_at.astimezone(IST_TZ).date()
                    in_from = (
                        True
                        if resolved_from is None
                        else (bk.booking_date >= resolved_from or bk_created_ist >= resolved_from)
                    )
                    in_to = (
                        True
                        if resolved_to is None
                        else (bk.booking_date <= resolved_to or bk_created_ist <= resolved_to)
                    )
                    if not (in_from and in_to):
                        continue
                due = max(
                    Decimal("0.00"),
                    bk.total_amount
                    - bk.paid_amount
                    - pending_upi_by_booking.get(bk.id, Decimal("0.00")),
                ).quantize(Decimal("0.01"))
                if due > Decimal("0.00"):
                    outstanding_bk_amt += due
                    outstanding_bk_count += 1

            sess_stmt = select(PlayingSession).where(
                PlayingSession.additional_charge > Decimal("0.00"),
                PlayingSession.session_status != "CANCELLED",
            )
            if sport_id is not None:
                sess_stmt = sess_stmt.where(PlayingSession.sport_id == sport_id)
            for sess in self.db.scalars(sess_stmt).all():
                if resolved_from or resolved_to:
                    ref_dt = (sess.check_out_at or sess.check_in_at).astimezone(IST_TZ).date()
                    if resolved_from and ref_dt < resolved_from:
                        continue
                    if resolved_to and ref_dt > resolved_to:
                        continue
                due = max(
                    Decimal("0.00"),
                    sess.additional_charge
                    - paid_by_session.get(sess.id, Decimal("0.00"))
                    - pending_upi_by_session.get(sess.id, Decimal("0.00")),
                ).quantize(Decimal("0.01"))
                if due > Decimal("0.00"):
                    unpaid_extra_amt += due
                    unpaid_extra_count += 1

        pending_total_amt = (pending_upi_amt + outstanding_bk_amt + unpaid_extra_amt).quantize(Decimal("0.01"))
        pending_total_count = pending_upi_count + outstanding_bk_count + unpaid_extra_count

        return RevenueReportResponse(
            total_revenue=total_rev.quantize(Decimal("0.01")),
            cash_revenue=cash_rev.quantize(Decimal("0.01")),
            upi_revenue=upi_rev.quantize(Decimal("0.01")),
            membership_revenue=mem_rev.quantize(Decimal("0.01")),
            membership_cash_revenue=mem_cash.quantize(Decimal("0.01")),
            membership_upi_revenue=mem_upi.quantize(Decimal("0.01")),
            membership_transaction_count=mem_tx_count,
            booking_session_revenue=bk_rev.quantize(Decimal("0.01")),
            booking_cash_revenue=bk_cash.quantize(Decimal("0.01")),
            booking_upi_revenue=bk_upi.quantize(Decimal("0.01")),
            booking_payment_revenue=bk_initial_rev.quantize(Decimal("0.01")),
            session_overtime_revenue=sess_ot_rev.quantize(Decimal("0.01")),
            booking_transaction_count=bk_tx_count,
            refunded_total=refunded_total.quantize(Decimal("0.01")),
            pending_payments_amount=pending_total_amt,
            pending_payments_count=pending_total_count,
            pending_upi_amount=pending_upi_amt.quantize(Decimal("0.01")),
            pending_upi_count=pending_upi_count,
            outstanding_booking_amount=outstanding_bk_amt.quantize(Decimal("0.01")),
            outstanding_booking_count=outstanding_bk_count,
            unpaid_additional_charges_amount=unpaid_extra_amt.quantize(Decimal("0.01")),
            unpaid_additional_charges_count=unpaid_extra_count,
            period_start=resolved_from,
            period_end=resolved_to,
            by_sport=[
                SportRevenueBreakdown(
                    sport_name=name,
                    total_amount=amt.quantize(Decimal("0.01")),
                    transaction_count=by_sport_counts[name],
                )
                for name, amt in sorted(by_sport_totals.items())
            ],
            daily_series=[
                DailyRevenuePoint(
                    date=day,
                    cash_amount=vals["cash"].quantize(Decimal("0.01")),
                    upi_amount=vals["upi"].quantize(Decimal("0.01")),
                    membership_amount=vals["membership"].quantize(Decimal("0.01")),
                    booking_amount=vals["booking"].quantize(Decimal("0.01")),
                    total_amount=vals["total"].quantize(Decimal("0.01")),
                )
                for day, vals in sorted(daily_map.items())
            ],
        )

    def get_membership_summary(self, *, sport_id: Optional[uuid.UUID] = None) -> MembershipSummaryReport:
        today_ist = datetime.now(IST_TZ).date()
        soon_cutoff = today_ist + timedelta(days=7)
        memberships = self.membership_repo.list_memberships(sport_id=sport_id, limit=1000)

        active_count = 0
        expiring_soon_count = 0
        exhausted_count = 0
        expired_count = 0
        pending_count = 0
        cancelled_count = 0
        total_rev = Decimal("0.00")

        for m in memberships:
            effective_status = m.status
            if effective_status == "ACTIVE" and today_ist > m.expiry_date:
                effective_status = "EXPIRED"
            if effective_status == "ACTIVE":
                active_count += 1
                if today_ist <= m.expiry_date <= soon_cutoff:
                    expiring_soon_count += 1
            elif effective_status == "EXHAUSTED":
                exhausted_count += 1
            elif effective_status == "EXPIRED":
                expired_count += 1
            elif effective_status == "PENDING_PAYMENT":
                pending_count += 1
            elif effective_status == "CANCELLED":
                cancelled_count += 1

            if m.payment_status == "PAID":
                total_rev += m.plan_price_snapshot

        return MembershipSummaryReport(
            total_memberships=len(memberships),
            active_count=active_count,
            expiring_soon_count=expiring_soon_count,
            exhausted_count=exhausted_count,
            expired_count=expired_count,
            pending_payment_count=pending_count,
            cancelled_count=cancelled_count,
            total_membership_revenue=total_rev.quantize(Decimal("0.01")),
        )

    def get_payment_summary(
        self,
        *,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        payment_method: Optional[str] = None,
        payment_status: Optional[str] = None,
    ) -> PaymentSummaryReport:
        today_ist = datetime.now(IST_TZ).date()
        payments = self.list_payments(
            date_from=date_from,
            date_to=date_to,
            payment_method=payment_method,
            payment_status=payment_status,
            limit=100000,
        )

        todays_collection = Decimal("0.00")
        today_cash = Decimal("0.00")
        today_upi = Decimal("0.00")
        total_paid = Decimal("0.00")
        total_pending = Decimal("0.00")
        total_refunded = Decimal("0.00")
        paid_count = 0
        pending_count = 0
        failed_count = 0
        refunded_count = 0

        for p in payments:
            p_date = p.collected_at.astimezone(IST_TZ).date()
            if p.payment_status in ("PAID", "PARTIALLY_PAID", "REFUNDED"):
                net_amt = max(Decimal("0.00"), p.amount - (p.refund_amount or Decimal("0.00")))
                if p.payment_status == "PAID":
                    paid_count += 1
                elif p.payment_status == "REFUNDED":
                    refunded_count += 1
                    total_refunded += p.refund_amount or Decimal("0.00")
                if net_amt > Decimal("0.00"):
                    total_paid += net_amt
                    if p_date == today_ist:
                        todays_collection += net_amt
                        if p.payment_method == "CASH":
                            today_cash += net_amt
                        else:
                            today_upi += net_amt
            elif p.payment_status == "PENDING":
                pending_count += 1
                total_pending += p.amount
            elif p.payment_status == "FAILED":
                failed_count += 1

        return PaymentSummaryReport(
            todays_collection=todays_collection.quantize(Decimal("0.01")),
            today_cash=today_cash.quantize(Decimal("0.01")),
            today_upi=today_upi.quantize(Decimal("0.01")),
            total_paid_amount=total_paid.quantize(Decimal("0.01")),
            total_pending_amount=total_pending.quantize(Decimal("0.01")),
            total_refunded_amount=total_refunded.quantize(Decimal("0.01")),
            paid_count=paid_count,
            pending_count=pending_count,
            failed_count=failed_count,
            refunded_count=refunded_count,
        )
