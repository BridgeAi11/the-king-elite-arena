from datetime import datetime
from typing import List, Optional
import uuid

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.customer import Customer
from app.models.payment import Invoice, Payment


class BillingRepository:
    """Data access for counter payments and immutable billing invoices."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def next_payment_sequence(self, year: int) -> int:
        sql = text(
            """
            INSERT INTO payment_sequences (year, last_seq)
            VALUES (:year, 1)
            ON CONFLICT (year) DO UPDATE
            SET last_seq = payment_sequences.last_seq + 1
            RETURNING last_seq
            """
        )
        return int(self.db.execute(sql, {"year": year}).scalar_one())

    def next_invoice_sequence(self, year: int) -> int:
        sql = text(
            """
            INSERT INTO invoice_sequences (year, last_seq)
            VALUES (:year, 1)
            ON CONFLICT (year) DO UPDATE
            SET last_seq = invoice_sequences.last_seq + 1
            RETURNING last_seq
            """
        )
        return int(self.db.execute(sql, {"year": year}).scalar_one())

    def get_payment_by_id(self, payment_id: uuid.UUID, *, for_update: bool = False) -> Optional[Payment]:
        stmt = (
            select(Payment)
            .options(
                joinedload(Payment.customer),
                joinedload(Payment.collector),
                joinedload(Payment.verifier),
            )
            .where(Payment.id == payment_id)
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=Payment)
        return self.db.scalar(stmt)

    def list_payments(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        booking_id: Optional[uuid.UUID] = None,
        payment_method: Optional[str] = None,
        payment_status: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Payment]:
        stmt = (
            select(Payment)
            .options(
                joinedload(Payment.customer),
                joinedload(Payment.collector),
                joinedload(Payment.verifier),
            )
            .order_by(Payment.collected_at.desc())
        )
        if customer_id:
            stmt = stmt.where(Payment.customer_id == customer_id)
        if booking_id:
            stmt = stmt.where(Payment.booking_id == booking_id)
        if payment_method:
            stmt = stmt.where(Payment.payment_method == payment_method.upper())
        if payment_status:
            stmt = stmt.where(Payment.payment_status == payment_status.upper())
        if date_from:
            stmt = stmt.where(Payment.collected_at >= date_from)
        if date_to:
            stmt = stmt.where(Payment.collected_at <= date_to)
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
                    Payment.receipt_number.ilike(term),
                    Payment.upi_transaction_ref.ilike(term),
                    Payment.customer_id.in_(cust_ids),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())

    def get_invoice_by_id(self, invoice_id: uuid.UUID, *, for_update: bool = False) -> Optional[Invoice]:
        stmt = (
            select(Invoice)
            .options(joinedload(Invoice.items), joinedload(Invoice.customer))
            .where(Invoice.id == invoice_id)
        )
        if for_update and self.db.bind and self.db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=Invoice)
        return self.db.scalar(stmt)

    def list_invoices(
        self,
        *,
        customer_id: Optional[uuid.UUID] = None,
        invoice_status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Invoice]:
        stmt = (
            select(Invoice)
            .options(joinedload(Invoice.items), joinedload(Invoice.customer))
            .order_by(Invoice.issued_at.desc())
        )
        if customer_id:
            stmt = stmt.where(Invoice.customer_id == customer_id)
        if invoice_status:
            stmt = stmt.where(Invoice.invoice_status == invoice_status.upper())
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Invoice.invoice_number.ilike(term),
                    Invoice.customer_name_snapshot.ilike(term),
                    Invoice.customer_mobile_snapshot.ilike(term),
                )
            )
        return list(self.db.scalars(stmt.limit(limit).offset(offset)).unique().all())
