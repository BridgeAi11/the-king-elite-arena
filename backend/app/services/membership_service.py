from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Tuple
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.duration import (
    format_delta_seconds_display as _format_delta_seconds_display,
    format_minutes_display as _format_minutes_display,
    format_seconds_display as _format_seconds_display,
)
from app.models.auth import User
from app.models.customer import Customer
from app.models.facility import Sport
from app.models.membership import CustomerMembership, MembershipPlan, MembershipTransaction
from app.models.payment import Payment
from app.repositories.audit_repository import AuditRepository
from app.repositories.billing_repository import BillingRepository
from app.repositories.membership_repository import MembershipRepository
from app.services.customer_service import apply_optional_aadhaar_to_customer
from app.schemas.membership import (
    CustomerMembershipRead,
    MembershipAssignRequest,
    MembershipPlanCreate,
    MembershipPlanRead,
    MembershipPlanUpdate,
    MembershipTransactionRead,
)

IST_TZ = ZoneInfo("Asia/Kolkata")


class MembershipService:
    """Membership plans, individual customer wallets, expiry enforcement, and atomic ledger deductions."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = MembershipRepository(db)
        self.billing_repo = BillingRepository(db)
        self.audit = AuditRepository(db)

    def _to_plan_read(self, plan: MembershipPlan) -> MembershipPlanRead:
        actual_hours = (Decimal(plan.included_minutes) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        grace_mins = int(plan.grace_minutes or 0)
        grace_hours = (Decimal(grace_mins) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_mins = plan.included_minutes + grace_mins
        total_hours = (Decimal(total_mins) / Decimal(60)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return MembershipPlanRead(
            id=plan.id,
            name=plan.name,
            sport_id=plan.sport_id,
            sport_name=plan.sport.name if plan.sport else "Unknown",
            price=plan.price,
            validity_days=plan.validity_days,
            included_minutes=plan.included_minutes,
            included_hours=actual_hours,
            grace_minutes=grace_mins,
            grace_hours=grace_hours,
            total_available_minutes=total_mins,
            total_available_hours=total_hours,
            additional_hour_rate=plan.additional_hour_rate,
            is_active=plan.is_active,
            description=plan.description,
            benefits=plan.benefits or [],
            terms=plan.terms,
            display_order=plan.display_order,
            show_on_website=plan.show_on_website,
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )

    def _refresh_expiry_if_needed(self, membership: CustomerMembership, today_ist: date) -> bool:
        if membership.status == "ACTIVE" and today_ist > membership.expiry_date:
            membership.status = "EXPIRED"
            return True
        if (
            membership.status == "ACTIVE"
            and membership.remaining_seconds == 0
            and (membership.grace_remaining_seconds or 0) == 0
        ):
            membership.status = "EXHAUSTED"
            return True
        return False

    def _to_membership_read(
        self, m: CustomerMembership, *, include_transactions: bool = False
    ) -> CustomerMembershipRead:
        txs = []
        if include_transactions:
            for t in m.transactions:
                is_grace_tx = t.transaction_type in ("CREDIT_GRACE", "DEDUCT_GRACE")
                if is_grace_tx:
                    sec_delta = t.grace_seconds_delta if t.grace_seconds_delta != 0 else t.seconds_delta
                else:
                    sec_delta = (
                        t.seconds_delta
                        if (t.seconds_delta or t.minutes_delta == 0)
                        else t.minutes_delta * 60
                    )
                txs.append(
                    MembershipTransactionRead(
                        id=t.id,
                        customer_membership_id=t.customer_membership_id,
                        playing_session_id=t.playing_session_id,
                        transaction_type=t.transaction_type,
                        minutes_delta=t.minutes_delta,
                        balance_before_minutes=t.balance_before_minutes,
                        balance_after_minutes=t.balance_after_minutes,
                        seconds_delta=sec_delta,
                        balance_before_seconds=t.balance_before_seconds,
                        balance_after_seconds=t.balance_after_seconds,
                        balance_category="GRACE" if is_grace_tx else "ACTUAL",
                        actual_seconds_delta=t.actual_seconds_delta,
                        grace_seconds_delta=t.grace_seconds_delta,
                        grace_balance_before_seconds=t.grace_balance_before_seconds,
                        grace_balance_after_seconds=t.grace_balance_after_seconds,
                        duration_display=_format_delta_seconds_display(sec_delta),
                        notes=t.notes,
                        created_by=t.created_by,
                        created_at=t.created_at,
                    )
                )
        rem_secs = m.remaining_seconds
        con_secs = m.consumed_seconds
        grace_total_mins = int(m.grace_total_minutes or 0)
        grace_con_mins = int(m.grace_consumed_minutes or 0)
        grace_rem_mins = int(m.grace_remaining_minutes or 0)
        grace_total_secs = int(m.grace_total_seconds or 0)
        grace_con_secs = int(m.grace_consumed_seconds or 0)
        grace_rem_secs = int(m.grace_remaining_seconds or 0)
        total_avail_mins = m.total_minutes + grace_total_mins
        total_avail_secs = m.total_seconds + grace_total_secs
        total_rem_secs = rem_secs + grace_rem_secs
        return CustomerMembershipRead(
            id=m.id,
            customer_id=m.customer_id,
            customer_name=m.customer.full_name,
            customer_code=m.customer.customer_code,
            mobile_number=m.customer.mobile_number,
            plan_id=m.plan_id,
            plan_name=m.plan_name_snapshot or (m.plan.name if m.plan else "Membership"),
            plan_price=m.plan_price_snapshot,
            sport_id=m.sport_id,
            sport_name=m.sport.name if m.sport else "Unknown",
            total_minutes=m.total_minutes,
            reserved_minutes=m.reserved_minutes,
            consumed_minutes=m.consumed_minutes,
            remaining_minutes=m.remaining_minutes,
            total_seconds=m.total_seconds,
            reserved_seconds=m.reserved_seconds,
            consumed_seconds=con_secs,
            remaining_seconds=rem_secs,
            grace_total_minutes=grace_total_mins,
            grace_consumed_minutes=grace_con_mins,
            grace_remaining_minutes=grace_rem_mins,
            grace_total_seconds=grace_total_secs,
            grace_consumed_seconds=grace_con_secs,
            grace_remaining_seconds=grace_rem_secs,
            grace_remaining_hours_display=_format_seconds_display(grace_rem_secs),
            total_available_minutes=total_avail_mins,
            total_available_seconds=total_avail_secs,
            total_remaining_seconds=total_rem_secs,
            total_remaining_hours_display=_format_seconds_display(total_rem_secs),
            consumed_minutes_decimal=(Decimal(con_secs) / Decimal(60)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            remaining_minutes_decimal=(Decimal(rem_secs) / Decimal(60)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            ),
            remaining_hours_display=_format_seconds_display(rem_secs),
            purchase_date=m.purchase_date,
            start_date=m.start_date,
            expiry_date=m.expiry_date,
            payment_status=m.payment_status,
            status=m.status,
            has_aadhaar=m.customer.has_aadhaar if m.customer else False,
            aadhaar_masked=m.customer.aadhaar_masked if m.customer else None,
            notes=m.notes,
            created_at=m.created_at,
            updated_at=m.updated_at,
            transactions=txs,
        )

    def list_plans(
        self, *, sport_id: Optional[uuid.UUID] = None, active_only: Optional[bool] = None
    ) -> List[MembershipPlanRead]:
        return [
            self._to_plan_read(p)
            for p in self.repo.list_plans(sport_id=sport_id, active_only=active_only)
        ]

    def get_plan(self, plan_id: uuid.UUID) -> MembershipPlanRead:
        plan = self.repo.get_plan_by_id(plan_id)
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership plan not found.",
            )
        return self._to_plan_read(plan)

    def create_plan(
        self,
        *,
        payload: MembershipPlanCreate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> MembershipPlanRead:
        sport = self.db.get(Sport, payload.sport_id)
        if sport is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sport not found.")
        if self.repo.get_plan_by_name(payload.name) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Membership plan '{payload.name}' already exists.",
            )

        plan = MembershipPlan(
            name=payload.name.strip(),
            sport_id=sport.id,
            price=payload.price,
            validity_days=payload.validity_days,
            included_minutes=payload.included_minutes,
            grace_minutes=payload.grace_minutes or 0,
            additional_hour_rate=payload.additional_hour_rate,
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
            benefits=[b.strip() for b in payload.benefits if b.strip()],
            terms=payload.terms.strip() if payload.terms else None,
            display_order=payload.display_order,
            show_on_website=payload.show_on_website,
            created_by=actor.id,
        )
        self.db.add(plan)
        self.db.flush()

        self.audit.create(
            action="MEMBERSHIP_PLAN_CREATED",
            resource_type="membership_plan",
            resource_id=str(plan.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"name": plan.name, "sport": sport.name, "price": str(plan.price)},
        )
        self.db.commit()
        loaded = self.repo.get_plan_by_id(plan.id)
        return self._to_plan_read(loaded or plan)

    def update_plan(
        self,
        *,
        plan_id: uuid.UUID,
        payload: MembershipPlanUpdate,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> MembershipPlanRead:
        plan = self.repo.get_plan_by_id(plan_id)
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership plan not found.",
            )

        changes = {}
        if payload.name is not None:
            dup = self.repo.get_plan_by_name(payload.name)
            if dup is not None and dup.id != plan.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Membership plan '{payload.name}' already exists.",
                )
            plan.name = payload.name.strip()
            changes["name"] = plan.name
        if payload.price is not None:
            plan.price = payload.price
            changes["price"] = str(payload.price)
        if payload.validity_days is not None:
            plan.validity_days = payload.validity_days
            changes["validity_days"] = payload.validity_days
        if payload.included_minutes is not None:
            plan.included_minutes = payload.included_minutes
            changes["included_minutes"] = payload.included_minutes
        elif payload.included_hours is not None:
            plan.included_minutes = int((payload.included_hours * Decimal(60)).to_integral_value())
            changes["included_minutes"] = plan.included_minutes
        if payload.grace_minutes is not None:
            plan.grace_minutes = payload.grace_minutes
            changes["grace_minutes"] = payload.grace_minutes
        elif payload.grace_hours is not None:
            plan.grace_minutes = int((payload.grace_hours * Decimal(60)).to_integral_value())
            changes["grace_minutes"] = plan.grace_minutes
        if payload.additional_hour_rate is not None:
            plan.additional_hour_rate = payload.additional_hour_rate
            changes["additional_hour_rate"] = str(payload.additional_hour_rate)
        if payload.description is not None:
            plan.description = payload.description.strip() if payload.description else None
            changes["description"] = plan.description
        if payload.is_active is not None:
            plan.is_active = payload.is_active
            changes["is_active"] = payload.is_active
        if payload.benefits is not None:
            plan.benefits = [b.strip() for b in payload.benefits if b.strip()]
            changes["benefits"] = plan.benefits
        if payload.terms is not None:
            plan.terms = payload.terms.strip() if payload.terms else None
            changes["terms"] = plan.terms
        if payload.display_order is not None:
            plan.display_order = payload.display_order
            changes["display_order"] = payload.display_order
        if payload.show_on_website is not None:
            plan.show_on_website = payload.show_on_website
            changes["show_on_website"] = payload.show_on_website

        # Historical customer_memberships retain their own snapshots (plan_name_snapshot, plan_price_snapshot, total_minutes)
        self.audit.create(
            action="MEMBERSHIP_PLAN_UPDATED",
            resource_type="membership_plan",
            resource_id=str(plan.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"changes": changes},
        )
        self.db.commit()
        loaded = self.repo.get_plan_by_id(plan.id)
        return self._to_plan_read(loaded or plan)

    def assign_membership(
        self,
        *,
        payload: MembershipAssignRequest,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> CustomerMembershipRead:
        """Assign an individual membership plan to a customer with optional immediate payment."""
        now_utc = datetime.now(timezone.utc)
        today_ist = now_utc.astimezone(IST_TZ).date()

        customer = self.db.get(Customer, payload.customer_id)
        if customer is None or customer.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Customer not found or not ACTIVE.",
            )

        plan = self.repo.get_plan_by_id(payload.plan_id)
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Membership plan not found.",
            )
        if not plan.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Membership plan '{plan.name}' is inactive.",
            )

        sport = self.db.get(Sport, plan.sport_id)
        if sport is None or not sport.is_active or not sport.membership_eligible:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This sport is not active or not eligible for memberships.",
            )

        aadhaar_audit = apply_optional_aadhaar_to_customer(
            customer,
            aadhaar_number=payload.aadhaar_number,
            aadhaar_consent=payload.aadhaar_consent,
            aadhaar_purpose=payload.aadhaar_purpose,
            now_utc=now_utc,
        )

        start_date = payload.start_date or today_ist
        expiry_date = start_date + timedelta(days=plan.validity_days)

        is_paid = False
        if payload.collect_payment:
            if payload.payment_method == "CASH":
                is_paid = True
            elif payload.payment_method == "UPI_GPAY":
                upi_confirmed = (
                    payload.confirm_upi_received
                    if payload.confirm_upi_received is not None
                    else payload.upi_verified
                )
                if upi_confirmed:
                    is_paid = True

        membership_status = "ACTIVE" if is_paid else "PENDING_PAYMENT"
        payment_status = "PAID" if is_paid else "PENDING"

        total_secs = plan.included_minutes * 60
        grace_mins = int(plan.grace_minutes or 0)
        grace_secs = grace_mins * 60
        membership = CustomerMembership(
            customer_id=customer.id,
            plan_id=plan.id,
            sport_id=sport.id,
            plan_name_snapshot=plan.name,
            plan_price_snapshot=plan.price,
            total_minutes=plan.included_minutes,
            reserved_minutes=0,
            consumed_minutes=0,
            remaining_minutes=plan.included_minutes,
            total_seconds=total_secs,
            reserved_seconds=0,
            consumed_seconds=0,
            remaining_seconds=total_secs,
            grace_total_minutes=grace_mins,
            grace_consumed_minutes=0,
            grace_remaining_minutes=grace_mins,
            grace_total_seconds=grace_secs,
            grace_consumed_seconds=0,
            grace_remaining_seconds=grace_secs,
            purchase_date=now_utc,
            start_date=start_date,
            expiry_date=expiry_date,
            payment_status=payment_status,
            status=membership_status,
            notes=payload.notes.strip() if payload.notes else None,
            purchased_by=actor.id,
        )
        self.db.add(membership)
        self.db.flush()

        if is_paid:
            self.db.add(
                MembershipTransaction(
                    customer_membership_id=membership.id,
                    transaction_type="CREDIT_PURCHASE",
                    minutes_delta=plan.included_minutes,
                    balance_before_minutes=0,
                    balance_after_minutes=plan.included_minutes,
                    seconds_delta=total_secs,
                    balance_before_seconds=0,
                    balance_after_seconds=total_secs,
                    actual_seconds_delta=total_secs,
                    grace_seconds_delta=0,
                    grace_balance_before_seconds=0,
                    grace_balance_after_seconds=0,
                    notes=f"Initial actual purchased hours for {plan.name} ({plan.included_minutes}m / {total_secs}s)",
                    created_by=actor.id,
                    created_at=now_utc,
                )
            )
            if grace_secs > 0:
                self.db.add(
                    MembershipTransaction(
                        customer_membership_id=membership.id,
                        transaction_type="CREDIT_GRACE",
                        minutes_delta=0,
                        balance_before_minutes=plan.included_minutes,
                        balance_after_minutes=plan.included_minutes,
                        seconds_delta=grace_secs,
                        balance_before_seconds=total_secs,
                        balance_after_seconds=total_secs,
                        actual_seconds_delta=0,
                        grace_seconds_delta=grace_secs,
                        grace_balance_before_seconds=0,
                        grace_balance_after_seconds=grace_secs,
                        notes=f"Additional complimentary grace hours for {plan.name} ({grace_mins}m / {grace_secs}s)",
                        created_by=actor.id,
                        created_at=now_utc,
                    )
                )

        if payload.collect_payment:
            cleaned_upi_ref = (
                payload.upi_transaction_ref.strip()
                if payload.upi_transaction_ref and payload.upi_transaction_ref.strip()
                else None
            )
            if cleaned_upi_ref:
                dup_upi = self.db.scalar(
                    select(Payment).where(
                        Payment.upi_transaction_ref == cleaned_upi_ref,
                        Payment.payment_status.in_(["PAID", "PENDING"]),
                    )
                )
                if dup_upi is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"UPI transaction reference '{cleaned_upi_ref}' already exists.",
                    )

            prior_mem_exists = (
                self.db.scalar(
                    select(CustomerMembership.id).where(
                        CustomerMembership.customer_id == customer.id,
                        CustomerMembership.sport_id == sport.id,
                        CustomerMembership.id != membership.id,
                        CustomerMembership.status != "CANCELLED",
                    )
                )
                is not None
            )
            tx_type = "MEMBERSHIP_RENEWAL" if prior_mem_exists else "MEMBERSHIP_PURCHASE"

            seq = self.billing_repo.next_payment_sequence(now_utc.astimezone(IST_TZ).year)
            receipt_number = f"PAY-{now_utc.astimezone(IST_TZ).year}-{seq:06d}"
            self.db.add(
                Payment(
                    receipt_number=receipt_number,
                    customer_id=customer.id,
                    customer_membership_id=membership.id,
                    amount=plan.price,
                    transaction_type=tx_type,
                    payment_method=payload.payment_method,
                    payment_status="PAID" if is_paid else "PENDING",
                    upi_transaction_ref=cleaned_upi_ref,
                    upi_verified=(payload.payment_method == "UPI_GPAY" and is_paid),
                    upi_verified_by=actor.id if (payload.payment_method == "UPI_GPAY" and is_paid) else None,
                    upi_verified_at=now_utc if (payload.payment_method == "UPI_GPAY" and is_paid) else None,
                    collected_by=actor.id,
                    collected_at=now_utc,
                    notes=f"Membership assignment: {plan.name}",
                )
            )

        self.audit.create(
            action="MEMBERSHIP_ASSIGNED",
            resource_type="customer_membership",
            resource_id=str(membership.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={
                "customer_id": str(customer.id),
                "plan_name": plan.name,
                "sport": sport.name,
                "status": membership_status,
                "payment_status": payment_status,
                **(aadhaar_audit or {}),
            },
        )
        self.db.commit()
        loaded = self.repo.get_membership_by_id(membership.id)
        result = self._to_membership_read(loaded or membership, include_transactions=True)
        if membership.status == "ACTIVE":
            try:
                from app.services.notification_service import NotificationService

                NotificationService(self.db).dispatch_event_channels(
                    event_type="MEMBERSHIP_PURCHASE",
                    customer_id=customer.id,
                    recipient_phone=customer.mobile_number,
                    variables={
                        "customer_name": customer.full_name,
                        "plan_name": plan.name,
                        "sport_name": sport.name,
                        "membership_expiry": membership.expiry_date.isoformat(),
                        "remaining_hours": _format_seconds_display(
                            membership.remaining_seconds + (membership.grace_remaining_seconds or 0)
                        ),
                    },
                    idempotency_prefix=f"membership_purchase:{membership.id}",
                    customer_membership_id=membership.id,
                )
            except Exception:
                pass
        return result

    def list_memberships(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        sport_id: Optional[uuid.UUID] = None,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[CustomerMembershipRead]:
        today_ist = datetime.now(IST_TZ).date()
        records = self.repo.list_memberships(
            customer_id=customer_id,
            sport_id=sport_id,
            status=status_filter,
            search=search,
            limit=limit,
            offset=offset,
        )
        dirty = False
        for m in records:
            if self._refresh_expiry_if_needed(m, today_ist):
                dirty = True
        if dirty:
            self.db.commit()
        return [self._to_membership_read(m) for m in records]

    def get_membership(self, membership_id: uuid.UUID) -> CustomerMembershipRead:
        today_ist = datetime.now(IST_TZ).date()
        membership = self.repo.get_membership_by_id(membership_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer membership not found.",
            )
        if self._refresh_expiry_if_needed(membership, today_ist):
            self.db.commit()
        return self._to_membership_read(membership, include_transactions=True)

    def cancel_membership(
        self,
        *,
        membership_id: uuid.UUID,
        reason: str,
        actor: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> CustomerMembershipRead:
        membership = self.repo.get_membership_by_id(membership_id, for_update=True)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer membership not found.",
            )
        if membership.status in ("CANCELLED", "EXPIRED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel a membership that is already {membership.status}.",
            )
        membership.status = "CANCELLED"
        cancel_note = f"Cancelled: {reason.strip()}"
        membership.notes = f"{membership.notes}\n{cancel_note}".strip() if membership.notes else cancel_note

        self.audit.create(
            action="MEMBERSHIP_CANCELLED",
            resource_type="customer_membership",
            resource_id=str(membership.id),
            actor_user_id=actor.id,
            actor_role=actor.role.name,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"reason": reason.strip()},
        )
        self.db.commit()
        loaded = self.repo.get_membership_by_id(membership.id)
        return self._to_membership_read(loaded or membership, include_transactions=True)

    def validate_membership_for_checkin(
        self,
        *,
        customer_id: uuid.UUID,
        sport_id: uuid.UUID,
        customer_membership_id: Optional[uuid.UUID] = None,
    ) -> CustomerMembership:
        """Lock and validate an individual customer's sport-specific membership for session start."""
        today_ist = datetime.now(IST_TZ).date()
        if customer_membership_id is not None:
            membership = self.repo.get_membership_by_id(customer_membership_id, for_update=True)
            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected membership was not found.",
                )
            if membership.customer_id != customer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Membership belongs to a different customer. Group members cannot share membership balances.",
                )
            if membership.sport_id != sport_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Membership cannot be used for a different sport.",
                )
        else:
            membership = self.repo.get_active_membership_for_customer_sport(
                customer_id, sport_id, for_update=True
            )
            if membership is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No active paid membership with remaining balance found for this customer and sport.",
                )

        if self._refresh_expiry_if_needed(membership, today_ist):
            self.db.flush()

        if membership.payment_status != "PAID" or membership.status == "PENDING_PAYMENT":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Membership payment is pending. Collect/verify payment before usage.",
            )
        if membership.status == "EXPIRED" or today_ist > membership.expiry_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Membership is expired and cannot be used.",
            )
        if membership.status == "EXHAUSTED" or (
            membership.remaining_seconds + (membership.grace_remaining_seconds or 0)
        ) <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Membership balance is exhausted.",
            )
        if membership.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Membership is {membership.status} and cannot be used.",
            )
        return membership

    def deduct_session_usage(
        self,
        *,
        membership_id: uuid.UUID,
        playing_session_id: uuid.UUID,
        actual_active_seconds: int,
        actor: User,
    ) -> Tuple[int, int]:
        """
        Atomically deduct ONLY actual accumulated active playing seconds from a locked
        membership wallet (no minimum duration, no billing increment, no rounding).

        Returns (deducted_seconds, uncovered_seconds).
        """
        membership = self.repo.get_membership_by_id(membership_id, for_update=True)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked customer membership not found.",
            )

        if self.repo.has_session_deduction(membership.id, playing_session_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Session time has already been deducted from this membership.",
            )

        if actual_active_seconds <= 0:
            return 0, 0

        remaining_to_cover = int(actual_active_seconds)
        actual_before_secs = membership.remaining_seconds
        actual_before_mins = membership.remaining_minutes
        actual_deducted_secs = min(remaining_to_cover, actual_before_secs)
        leftover_secs = remaining_to_cover - actual_deducted_secs

        if actual_deducted_secs > 0:
            membership.consumed_seconds += actual_deducted_secs
            membership.remaining_seconds = actual_before_secs - actual_deducted_secs
            membership.remaining_minutes = membership.remaining_seconds // 60
            membership.consumed_minutes = max(
                0,
                membership.total_minutes - membership.remaining_minutes - membership.reserved_minutes,
            )
            try:
                self.db.add(
                    MembershipTransaction(
                        customer_membership_id=membership.id,
                        playing_session_id=playing_session_id,
                        transaction_type="DEDUCT_SESSION",
                        minutes_delta=membership.remaining_minutes - actual_before_mins,
                        balance_before_minutes=actual_before_mins,
                        balance_after_minutes=membership.remaining_minutes,
                        seconds_delta=-actual_deducted_secs,
                        balance_before_seconds=actual_before_secs,
                        balance_after_seconds=membership.remaining_seconds,
                        actual_seconds_delta=-actual_deducted_secs,
                        grace_seconds_delta=0,
                        grace_balance_before_seconds=membership.grace_remaining_seconds,
                        grace_balance_after_seconds=membership.grace_remaining_seconds,
                        notes=(
                            f"Actual purchased hours deducted: "
                            f"{_format_delta_seconds_display(-actual_deducted_secs).lstrip('-')} ({actual_deducted_secs}s)"
                        ),
                        created_by=actor.id,
                    )
                )
                self.db.flush()
            except IntegrityError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Duplicate session deduction prevented.",
                ) from exc

        grace_before_secs = int(membership.grace_remaining_seconds or 0)
        grace_deducted_secs = min(leftover_secs, grace_before_secs) if leftover_secs > 0 else 0
        uncovered_secs = max(0, leftover_secs - grace_deducted_secs)

        if grace_deducted_secs > 0:
            membership.grace_consumed_seconds += grace_deducted_secs
            membership.grace_remaining_seconds = grace_before_secs - grace_deducted_secs
            membership.grace_remaining_minutes = membership.grace_remaining_seconds // 60
            membership.grace_consumed_minutes = max(
                0,
                membership.grace_total_minutes - membership.grace_remaining_minutes,
            )
            try:
                self.db.add(
                    MembershipTransaction(
                        customer_membership_id=membership.id,
                        playing_session_id=playing_session_id,
                        transaction_type="DEDUCT_GRACE",
                        minutes_delta=0,
                        balance_before_minutes=membership.remaining_minutes,
                        balance_after_minutes=membership.remaining_minutes,
                        seconds_delta=-grace_deducted_secs,
                        balance_before_seconds=membership.remaining_seconds,
                        balance_after_seconds=membership.remaining_seconds,
                        actual_seconds_delta=0,
                        grace_seconds_delta=-grace_deducted_secs,
                        grace_balance_before_seconds=grace_before_secs,
                        grace_balance_after_seconds=membership.grace_remaining_seconds,
                        notes=(
                            f"Complimentary grace hours deducted (actual balance exhausted): "
                            f"{_format_delta_seconds_display(-grace_deducted_secs).lstrip('-')} ({grace_deducted_secs}s)"
                        ),
                        created_by=actor.id,
                    )
                )
                self.db.flush()
            except IntegrityError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Duplicate grace deduction prevented.",
                ) from exc

        if membership.remaining_seconds == 0 and (membership.grace_remaining_seconds or 0) == 0:
            membership.status = "EXHAUSTED"

        return actual_deducted_secs + grace_deducted_secs, uncovered_secs
