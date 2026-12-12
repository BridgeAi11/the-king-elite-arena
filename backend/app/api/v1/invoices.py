from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.billing import InvoiceCreate, InvoiceRead
from app.services.billing_service import BillingService

router = APIRouter(prefix="/invoices", tags=["Billing & Invoices"])


@router.get("", response_model=List[InvoiceRead])
def list_invoices(
    customer_id: Optional[uuid.UUID] = Query(default=None),
    invoice_status: Optional[str] = Query(
        default=None,
        pattern="^(DRAFT|ISSUED|PARTIALLY_PAID|PAID|VOID)$",
    ),
    search: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[InvoiceRead]:
    """List generated billing invoices."""
    return BillingService(db).list_invoices(
        customer_id=customer_id,
        invoice_status=invoice_status,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> InvoiceRead:
    """Generate a billing invoice with immutable customer, sport, and pricing snapshots."""
    return BillingService(db).create_invoice(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/{invoice_id}", response_model=InvoiceRead)
def get_invoice(
    invoice_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> InvoiceRead:
    """Get invoice breakdown and line items."""
    return BillingService(db).get_invoice(invoice_id)


@router.get("/{invoice_id}/print", response_class=HTMLResponse)
def print_invoice(
    invoice_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Return a printable HTML invoice view."""
    html = BillingService(db).render_printable_invoice_html(invoice_id)
    return HTMLResponse(content=html)
