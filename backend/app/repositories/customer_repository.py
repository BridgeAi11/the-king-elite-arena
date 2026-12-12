from typing import List, Optional
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingParticipant
from app.models.customer import Customer
from app.models.membership import CustomerMembership
from app.models.payment import Payment


class CustomerRepository:
    """Database access operations for customer profiles and histories."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, customer_id: uuid.UUID) -> Optional[Customer]:
        return self.db.scalar(select(Customer).where(Customer.id == customer_id))

    def get_by_mobile(self, mobile_number: str) -> Optional[Customer]:
        return self.db.scalar(
            select(Customer).where(Customer.mobile_number == mobile_number)
        )

    def get_by_code(self, customer_code: str) -> Optional[Customer]:
        return self.db.scalar(
            select(Customer).where(Customer.customer_code == customer_code.upper().strip())
        )

    def list_customers(
        self,
        *,
        search: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Customer]:
        stmt = select(Customer).order_by(Customer.created_at.desc())

        if status:
            stmt = stmt.where(Customer.status == status.upper())

        if search and search.strip():
            term = f"%{search.strip()}%"
            booking_customer_ids = (
                select(BookingParticipant.customer_id)
                .join(Booking, Booking.id == BookingParticipant.booking_id)
                .where(Booking.booking_reference.ilike(term))
            )
            stmt = stmt.where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.mobile_number.ilike(term),
                    Customer.customer_code.ilike(term),
                    Customer.id.in_(booking_customer_ids),
                )
            )

        stmt = stmt.limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    def next_customer_code(self) -> str:
        count = self.db.scalar(select(func.count()).select_from(Customer)) or 0
        seq = int(count) + 1
        while True:
            candidate = f"CUST-{seq:05d}"
            if self.get_by_code(candidate) is None:
                return candidate
            seq += 1

    def get_customer_bookings(self, customer_id: uuid.UUID) -> List[Booking]:
        participant_booking_ids = select(BookingParticipant.booking_id).where(
            BookingParticipant.customer_id == customer_id
        )
        stmt = (
            select(Booking)
            .where(
                or_(
                    Booking.primary_customer_id == customer_id,
                    Booking.id.in_(participant_booking_ids),
                )
            )
            .order_by(Booking.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_customer_payments(self, customer_id: uuid.UUID) -> List[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.customer_id == customer_id)
            .order_by(Payment.collected_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_customer_memberships(self, customer_id: uuid.UUID) -> List[CustomerMembership]:
        stmt = (
            select(CustomerMembership)
            .where(CustomerMembership.customer_id == customer_id)
            .order_by(CustomerMembership.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())
