from datetime import date
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.auth import User
from app.schemas.billing import (
    MembershipSummaryReport,
    PaymentSummaryReport,
    RevenueReportResponse,
)
from app.services.billing_service import BillingService

router = APIRouter(prefix="/reports", tags=["Financial & Membership Reports"])


@router.get("/revenue", response_model=RevenueReportResponse)
def get_revenue_report(
    period: Optional[str] = Query(default=None, pattern="^(today|week|month|all)$"),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    sport_id: Optional[uuid.UUID] = Query(default=None),
    payment_method: Optional[str] = Query(default=None, pattern="^(CASH|UPI_GPAY)$"),
    payment_status: Optional[str] = Query(
        default=None,
        pattern="^(PENDING|PARTIALLY_PAID|PAID|FAILED|REFUNDED|CANCELLED)$",
    ),
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> RevenueReportResponse:
    """Revenue summary and sport/method/category breakdowns (Admin only)."""
    return BillingService(db).get_revenue_report(
        period=period,
        date_from=date_from,
        date_to=date_to,
        sport_id=sport_id,
        payment_method=payment_method,
        payment_status=payment_status,
    )


@router.get("/membership-summary", response_model=MembershipSummaryReport)
def get_membership_summary(
    sport_id: Optional[uuid.UUID] = Query(default=None),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> MembershipSummaryReport:
    """Membership KPI summary (active, expiring soon, exhausted, revenue)."""
    return BillingService(db).get_membership_summary(sport_id=sport_id)


@router.get("/payment-summary", response_model=PaymentSummaryReport)
def get_payment_summary(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    payment_method: Optional[str] = Query(default=None, pattern="^(CASH|UPI_GPAY)$"),
    payment_status: Optional[str] = Query(
        default=None,
        pattern="^(PENDING|PARTIALLY_PAID|PAID|FAILED|REFUNDED|CANCELLED)$",
    ),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> PaymentSummaryReport:
    """Daily counter collection, Cash vs UPI breakdown, and pending payment totals."""
    return BillingService(db).get_payment_summary(
        date_from=date_from,
        date_to=date_to,
        payment_method=payment_method,
        payment_status=payment_status,
    )
