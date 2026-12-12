from typing import List, Optional
import uuid

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.booking import Booking, BookingParticipant
from app.models.customer import Biometric, Customer
from app.models.facility import FacilityCapacity, Sport
from app.models.session import AttendanceEvent, PlayingSession


class SessionRepository:
    """Database access operations for playing sessions, attendance events, and sport capacity."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def next_session_sequence(self, year: int) -> int:
        sql = text(
            """
            INSERT INTO session_sequences (year, last_seq)
            VALUES (:year, 1)
            ON CONFLICT (year) DO UPDATE
            SET last_seq = session_sequences.last_seq + 1
            RETURNING last_seq
            """
        )
        return int(self.db.execute(sql, {"year": year}).scalar_one())

    def get_by_id(self, session_id: uuid.UUID, *, for_update: bool = False) -> Optional[PlayingSession]:
        stmt = (
            select(PlayingSession)
            .options(
                joinedload(PlayingSession.customer),
                joinedload(PlayingSession.booking),
                joinedload(PlayingSession.booking_participant),
                joinedload(PlayingSession.sport),
            )
            .where(PlayingSession.id == session_id)
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=PlayingSession)
        return self.db.scalar(stmt)

    def get_open_session_for_customer(
        self, customer_id: uuid.UUID, *, for_update: bool = False
    ) -> Optional[PlayingSession]:
        stmt = (
            select(PlayingSession)
            .options(
                joinedload(PlayingSession.customer),
                joinedload(PlayingSession.booking),
                joinedload(PlayingSession.booking_participant),
                joinedload(PlayingSession.sport),
            )
            .where(
                PlayingSession.customer_id == customer_id,
                PlayingSession.session_status.in_(["ACTIVE", "PAUSED", "OVERTIME"]),
            )
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=PlayingSession)
        return self.db.scalar(stmt)

    def list_sessions(
        self,
        *,
        status: Optional[str] = None,
        sport_id: Optional[uuid.UUID] = None,
        customer_id: Optional[uuid.UUID] = None,
        search: Optional[str] = None,
        active_only: bool = False,
        limit: int = 200,
        offset: int = 0,
    ) -> List[PlayingSession]:
        stmt = (
            select(PlayingSession)
            .options(
                joinedload(PlayingSession.customer),
                joinedload(PlayingSession.booking),
                joinedload(PlayingSession.booking_participant),
                joinedload(PlayingSession.sport),
            )
            .order_by(PlayingSession.check_in_at.desc())
        )
        if active_only:
            stmt = stmt.where(PlayingSession.session_status.in_(["ACTIVE", "PAUSED", "OVERTIME"]))
        elif status:
            stmt = stmt.where(PlayingSession.session_status == status.upper())
        if sport_id:
            stmt = stmt.where(PlayingSession.sport_id == sport_id)
        if customer_id:
            stmt = stmt.where(PlayingSession.customer_id == customer_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            cust_ids = select(Customer.id).where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.mobile_number.ilike(term),
                    Customer.customer_code.ilike(term),
                )
            )
            bk_ids = select(Booking.id).where(Booking.booking_reference.ilike(term))
            stmt = stmt.where(
                or_(
                    PlayingSession.session_code.ilike(term),
                    PlayingSession.customer_id.in_(cust_ids),
                    PlayingSession.booking_id.in_(bk_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())

    def get_capacity_for_sport(
        self, sport_id: uuid.UUID, *, for_update: bool = False
    ) -> Optional[FacilityCapacity]:
        stmt = (
            select(FacilityCapacity)
            .options(joinedload(FacilityCapacity.sport))
            .where(FacilityCapacity.sport_id == sport_id)
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=FacilityCapacity)
        return self.db.scalar(stmt)

    def list_capacities(self) -> List[FacilityCapacity]:
        stmt = (
            select(FacilityCapacity)
            .options(joinedload(FacilityCapacity.sport))
            .join(Sport, Sport.id == FacilityCapacity.sport_id)
            .order_by(Sport.name.asc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def find_pending_participant_for_customer(
        self, customer_id: uuid.UUID
    ) -> Optional[BookingParticipant]:
        stmt = (
            select(BookingParticipant)
            .join(Booking, Booking.id == BookingParticipant.booking_id)
            .options(joinedload(BookingParticipant.booking))
            .where(
                BookingParticipant.customer_id == customer_id,
                BookingParticipant.participant_status == "PENDING",
                Booking.booking_status.in_(["CONFIRMED", "PARTIALLY_STARTED", "IN_PROGRESS"]),
            )
            .order_by(Booking.booking_date.asc(), Booking.created_at.asc())
        )
        return self.db.scalar(stmt)

    def find_customer_by_biometric_token(self, token: str) -> Optional[tuple[Customer, Optional[Biometric]]]:
        bio = self.db.scalar(
            select(Biometric).where(
                Biometric.template_reference == token.strip(),
                Biometric.status == "ACTIVE",
            )
        )
        if bio is not None:
            cust = self.db.get(Customer, bio.customer_id)
            return (cust, bio) if cust else None
        # Development/test adapter fallback: allow CUST-00001 or DEV-TPL-<uuid> tokens
        cleaned = token.strip()
        if cleaned.upper().startswith("CUST-"):
            cust = self.db.scalar(select(Customer).where(Customer.customer_code == cleaned.upper()))
            return (cust, None) if cust else None
        if cleaned.startswith("DEV-TPL-"):
            parts = cleaned.split("-")
            if len(parts) >= 3:
                try:
                    cid = uuid.UUID("-".join(parts[2:7]))
                    cust = self.db.get(Customer, cid)
                    return (cust, None) if cust else None
                except ValueError:
                    pass
        return None

    def list_attendance_events(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        session_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> List[AttendanceEvent]:
        stmt = (
            select(AttendanceEvent)
            .options(
                joinedload(AttendanceEvent.customer),
                joinedload(AttendanceEvent.session),
                joinedload(AttendanceEvent.recorder),
            )
            .order_by(AttendanceEvent.event_timestamp.desc(), AttendanceEvent.created_at.desc())
        )
        if customer_id:
            stmt = stmt.where(AttendanceEvent.customer_id == customer_id)
        if session_id:
            stmt = stmt.where(AttendanceEvent.playing_session_id == session_id)
        if event_type:
            stmt = stmt.where(AttendanceEvent.event_type == event_type.upper())
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())
