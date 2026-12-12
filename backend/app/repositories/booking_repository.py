from datetime import date
from typing import List, Optional
import uuid

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking, BookingParticipant
from app.models.customer import Customer


class BookingRepository:
    """Database access operations for bookings and participants."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, booking_id: uuid.UUID) -> Optional[Booking]:
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.primary_customer),
                joinedload(Booking.sport),
                joinedload(Booking.creator),
                joinedload(Booking.participants).joinedload(BookingParticipant.customer),
            )
            .where(Booking.id == booking_id)
        )
        return self.db.scalar(stmt)

    def get_by_reference(self, booking_reference: str) -> Optional[Booking]:
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.primary_customer),
                joinedload(Booking.sport),
                joinedload(Booking.creator),
                joinedload(Booking.participants).joinedload(BookingParticipant.customer),
            )
            .where(Booking.booking_reference == booking_reference.upper().strip())
        )
        return self.db.scalar(stmt)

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
    ) -> List[Booking]:
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.primary_customer),
                joinedload(Booking.sport),
                joinedload(Booking.creator),
                joinedload(Booking.participants).joinedload(BookingParticipant.customer),
            )
            .order_by(Booking.created_at.desc())
        )

        if sport_id is not None:
            stmt = stmt.where(Booking.sport_id == sport_id)
        if booking_type:
            stmt = stmt.where(Booking.booking_type == booking_type.upper())
        if booking_status:
            stmt = stmt.where(Booking.booking_status == booking_status.upper())
        if payment_status:
            stmt = stmt.where(Booking.payment_status == payment_status.upper())
        if date_from is not None:
            stmt = stmt.where(Booking.booking_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(Booking.booking_date <= date_to)

        if search and search.strip():
            term = f"%{search.strip()}%"
            matching_customer_ids = select(Customer.id).where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.mobile_number.ilike(term),
                    Customer.customer_code.ilike(term),
                )
            )
            matching_participant_booking_ids = select(BookingParticipant.booking_id).where(
                BookingParticipant.customer_id.in_(matching_customer_ids)
            )
            stmt = stmt.where(
                or_(
                    Booking.booking_reference.ilike(term),
                    Booking.primary_customer_id.in_(matching_customer_ids),
                    Booking.id.in_(matching_participant_booking_ids),
                )
            )

        stmt = stmt.limit(limit).offset(offset)
        return list(self.db.scalars(stmt).unique().all())

    def next_sequence_for_year(self, year: int) -> int:
        """Atomically increment and return the per-year sequence number."""
        sql = text(
            """
            INSERT INTO booking_sequences (year, last_seq)
            VALUES (:year, 1)
            ON CONFLICT (year) DO UPDATE
            SET last_seq = booking_sequences.last_seq + 1
            RETURNING last_seq
            """
        )
        return int(self.db.execute(sql, {"year": year}).scalar_one())
