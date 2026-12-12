from datetime import date, datetime, time, timezone
from typing import List, Optional
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.biometric import BiometricDevice, BiometricEvent
from app.models.customer import Biometric, Customer


class BiometricRepository:
    """Data access helpers for biometric devices, enrolled identities, and scan events."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_devices(self, *, active_only: bool = False) -> List[BiometricDevice]:
        stmt = select(BiometricDevice).order_by(BiometricDevice.device_code.asc())
        if active_only:
            stmt = stmt.where(BiometricDevice.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def get_device_by_id(self, device_id: uuid.UUID) -> Optional[BiometricDevice]:
        return self.db.get(BiometricDevice, device_id)

    def get_device_by_code(self, device_code: str) -> Optional[BiometricDevice]:
        return self.db.scalar(
            select(BiometricDevice).where(BiometricDevice.device_code == device_code.strip())
        )

    def list_identities(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Biometric]:
        stmt = (
            select(Biometric)
            .options(joinedload(Biometric.customer))
            .order_by(Biometric.registered_at.desc())
        )
        if customer_id:
            stmt = stmt.where(Biometric.customer_id == customer_id)
        if status:
            stmt = stmt.where(Biometric.status == status)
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
                    Biometric.template_reference.ilike(term),
                    Biometric.device_id.ilike(term),
                    Biometric.customer_id.in_(cust_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())

    def get_identity_by_id(self, biometric_id: uuid.UUID) -> Optional[Biometric]:
        stmt = (
            select(Biometric)
            .options(joinedload(Biometric.customer))
            .where(Biometric.id == biometric_id)
        )
        return self.db.scalar(stmt)

    def count_active_identities_for_customer(self, customer_id: uuid.UUID) -> int:
        rows = self.db.scalars(
            select(Biometric).where(
                Biometric.customer_id == customer_id,
                Biometric.status == "ACTIVE",
                Biometric.consent_type == "BIOMETRIC",
            )
        ).all()
        return len(rows)

    def find_active_identity_by_token(self, token: str) -> Optional[Biometric]:
        cleaned = token.strip()
        stmt = (
            select(Biometric)
            .options(joinedload(Biometric.customer))
            .join(Customer, Customer.id == Biometric.customer_id)
            .where(
                Biometric.status == "ACTIVE",
                Customer.status == "ACTIVE",
                or_(
                    Biometric.template_reference == cleaned,
                    Biometric.template_hash == cleaned,
                    Customer.customer_code == cleaned,
                ),
            )
        )
        return self.db.scalar(stmt)

    def get_event_by_external_id(self, external_event_id: str) -> Optional[BiometricEvent]:
        return self.db.scalar(
            select(BiometricEvent).where(
                BiometricEvent.external_event_id == external_event_id.strip()
            )
        )

    def list_events(
        self,
        *,
        device_code: Optional[str] = None,
        customer_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = None,
        verification_result: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[BiometricEvent]:
        stmt = select(BiometricEvent).order_by(BiometricEvent.event_timestamp.desc())
        if device_code:
            stmt = stmt.where(BiometricEvent.device_code == device_code.strip())
        if customer_id:
            stmt = stmt.where(BiometricEvent.customer_id == customer_id)
        if event_type:
            stmt = stmt.where(BiometricEvent.event_type == event_type)
        if verification_result:
            stmt = stmt.where(BiometricEvent.verification_result == verification_result)
        if date_from:
            stmt = stmt.where(
                BiometricEvent.event_timestamp >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
            )
        if date_to:
            stmt = stmt.where(
                BiometricEvent.event_timestamp <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
            )
        if search and search.strip():
            term = f"%{search.strip()}%"
            cust_ids = select(Customer.id).where(
                or_(
                    Customer.full_name.ilike(term),
                    Customer.customer_code.ilike(term),
                    Customer.mobile_number.ilike(term),
                )
            )
            stmt = stmt.where(
                or_(
                    BiometricEvent.device_code.ilike(term),
                    BiometricEvent.template_reference.ilike(term),
                    BiometricEvent.external_event_id.ilike(term),
                    BiometricEvent.customer_id.in_(cust_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
