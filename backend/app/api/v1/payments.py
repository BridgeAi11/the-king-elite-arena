from datetime import date
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.billing import (
    PaymentCreate,
    PaymentRead,
    PaymentRefundRequest,
    PaymentVerifyRequest,
)
from app.services.billing_service import BillingService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get("", response_model=List[PaymentRead])
def list_payments(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    booking_id: Optional[uuid.UUID] = Query(default=None),
    payment_method: Optional[str] = Query(default=None, pattern="^(CASH|UPI_GPAY)$"),
    payment_status: Optional[str] = Query(
        default=None,
        pattern="^(PENDING|PARTIALLY_PAID|PAID|FAILED|REFUNDED|CANCELLED)$",
    ),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[PaymentRead]:
    """List counter payment records with filters and search."""
    return BillingService(db).list_payments(
        customer_id=customer_id,
        booking_id=booking_id,
        payment_method=payment_method,
        payment_status=payment_status,
        date_from=date_from,
        date_to=date_to,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> PaymentRead:
    """Record a counter Cash or UPI payment."""
    return BillingService(db).create_payment(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{payment_id}", response_model=PaymentRead)
def get_payment(
    payment_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> PaymentRead:
    """Get payment receipt details."""
    return BillingService(db).get_payment(payment_id)


@router.post("/{payment_id}/verify", response_model=PaymentRead)
def verify_payment(
    payment_id: uuid.UUID,
    payload: PaymentVerifyRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> PaymentRead:
    """Explicitly verify a pending UPI/GPay payment before marking it PAID."""
    return BillingService(db).verify_payment(
        payment_id=payment_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/{payment_id}/refund", response_model=PaymentRead)
def refund_payment(
    payment_id: uuid.UUID,
    payload: PaymentRefundRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> PaymentRead:
    """Refund a paid counter transaction with mandatory reason (Admin only)."""
    return BillingService(db).refund_payment(
        payment_id=payment_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
