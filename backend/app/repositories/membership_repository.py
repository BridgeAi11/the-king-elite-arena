from typing import List, Optional
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.customer import Customer
from app.models.membership import CustomerMembership, MembershipPlan, MembershipTransaction


class MembershipRepository:
    """Data access for membership plans, customer wallets, and immutable minute ledgers."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_plans(
        self, *, sport_id: Optional[uuid.UUID] = None, active_only: Optional[bool] = None
    ) -> List[MembershipPlan]:
        stmt = (
            select(MembershipPlan)
            .options(joinedload(MembershipPlan.sport))
            .order_by(MembershipPlan.created_at.desc())
        )
        if sport_id is not None:
            stmt = stmt.where(MembershipPlan.sport_id == sport_id)
        if active_only is not None:
            stmt = stmt.where(MembershipPlan.is_active.is_(active_only))
        return list(self.db.scalars(stmt).unique().all())

    def get_plan_by_id(self, plan_id: uuid.UUID) -> Optional[MembershipPlan]:
        stmt = (
            select(MembershipPlan)
            .options(joinedload(MembershipPlan.sport))
            .where(MembershipPlan.id == plan_id)
        )
        return self.db.scalar(stmt)

    def get_plan_by_name(self, name: str) -> Optional[MembershipPlan]:
        return self.db.scalar(
            select(MembershipPlan).where(MembershipPlan.name.ilike(name.strip()))
        )

    def get_membership_by_id(
        self, membership_id: uuid.UUID, *, for_update: bool = False
    ) -> Optional[CustomerMembership]:
        stmt = (
            select(CustomerMembership)
            .options(
                joinedload(CustomerMembership.customer),
                joinedload(CustomerMembership.plan),
                joinedload(CustomerMembership.sport),
                joinedload(CustomerMembership.transactions),
            )
            .where(CustomerMembership.id == membership_id)
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=CustomerMembership)
        return self.db.scalar(stmt)

    def list_memberships(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        sport_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[CustomerMembership]:
        stmt = (
            select(CustomerMembership)
            .options(
                joinedload(CustomerMembership.customer),
                joinedload(CustomerMembership.plan),
                joinedload(CustomerMembership.sport),
            )
            .order_by(CustomerMembership.created_at.desc())
        )
        if customer_id is not None:
            stmt = stmt.where(CustomerMembership.customer_id == customer_id)
        if sport_id is not None:
            stmt = stmt.where(CustomerMembership.sport_id == sport_id)
        if status:
            stmt = stmt.where(CustomerMembership.status == status.upper())
        if search and search.strip():
            term = f"%{search.strip()}%"
            cust_ids = select(Customer.id).where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.mobile_number.ilike(term),
                    Customer.customer_code.ilike(term),
                )
            )
            stmt = stmt.where(
                or_(
                    CustomerMembership.plan_name_snapshot.ilike(term),
                    CustomerMembership.customer_id.in_(cust_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())

    def get_active_membership_for_customer_sport(
        self, customer_id: uuid.UUID, sport_id: uuid.UUID, *, for_update: bool = False
    ) -> Optional[CustomerMembership]:
        stmt = (
            select(CustomerMembership)
            .where(
                CustomerMembership.customer_id == customer_id,
                CustomerMembership.sport_id == sport_id,
                CustomerMembership.status == "ACTIVE",
                CustomerMembership.payment_status == "PAID",
                (CustomerMembership.remaining_seconds + CustomerMembership.grace_remaining_seconds) > 0,
            )
            .order_by(CustomerMembership.expiry_date.asc(), CustomerMembership.created_at.asc())
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=CustomerMembership)
        return self.db.scalar(stmt)

    def has_session_deduction(
        self, customer_membership_id: uuid.UUID, playing_session_id: uuid.UUID
    ) -> bool:
        existing = self.db.scalar(
            select(MembershipTransaction.id).where(
                MembershipTransaction.customer_membership_id == customer_membership_id,
                MembershipTransaction.playing_session_id == playing_session_id,
                MembershipTransaction.transaction_type.in_(["DEDUCT_SESSION", "DEDUCT_GRACE"]),
            )
        )
        return existing is not None
