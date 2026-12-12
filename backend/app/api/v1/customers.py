from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limiter import get_client_ip
from app.models.auth import User
from app.schemas.customer import (
    CustomerAadhaarAccessRead,
    CustomerCreate,
    CustomerHistoryResponse,
    CustomerMergeRequest,
    CustomerRead,
    CustomerUpdate,
)
from app.schemas.membership import CustomerMembershipRead
from app.services.customer_service import CustomerService
from app.services.membership_service import MembershipService

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=List[CustomerRead])
def list_customers(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", pattern="^(ACTIVE|INACTIVE|SUSPENDED)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[CustomerRead]:
    """Search and filter customer profiles (Admin & Staff)."""
    customers = CustomerService(db).list_customers(
        search=search,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return [CustomerRead.model_validate(c) for c in customers]


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    response: Response,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerRead:
    """Register a customer with duplicate mobile detection and optional reuse."""
    customer, reused = CustomerService(db).create_customer(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    if reused:
        response.status_code = status.HTTP_200_OK
    return CustomerRead.model_validate(customer)


@router.post("/merge", response_model=CustomerRead)
def merge_customers(
    payload: CustomerMergeRequest,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerRead:
    """Controlled merge of a duplicate customer profile into a primary target profile."""
    merged = CustomerService(db).merge_customers(
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return CustomerRead.model_validate(merged)


@router.get("/{customer_id}", response_model=CustomerRead)
def get_customer(
    customer_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerRead:
    """Retrieve customer details by UUID."""
    customer = CustomerService(db).get_customer(customer_id)
    return CustomerRead.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    request: Request,
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerRead:
    """Update a customer profile."""
    customer = CustomerService(db).update_customer(
        customer_id=customer_id,
        payload=payload,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return CustomerRead.model_validate(customer)


@router.get("/{customer_id}/bookings", response_model=CustomerHistoryResponse)
def get_customer_bookings_history(
    customer_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerHistoryResponse:
    """Retrieve customer's individual & group bookings, payment history, and membership history."""
    return CustomerService(db).get_customer_history(customer_id)


@router.get("/{customer_id}/aadhaar", response_model=CustomerAadhaarAccessRead)
def get_customer_aadhaar_record(
    customer_id: uuid.UUID,
    request: Request,
    reveal: bool = Query(default=False),
    actor: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> CustomerAadhaarAccessRead:
    """Restricted Admin-only inspection of optional Aadhaar consent/masked status (audit logged)."""
    return CustomerService(db).get_customer_aadhaar(
        customer_id=customer_id,
        reveal=reveal,
        actor=actor,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )


@router.delete("/{customer_id}/aadhaar", response_model=CustomerRead)
def delete_customer_aadhaar_record(
    customer_id: uuid.UUID,
    request: Request,
    reason: Optional[str] = Query(default=None, max_length=255),
    actor: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> CustomerRead:
    """Erase optional Aadhaar data from a customer profile while preserving facility records."""
    customer = CustomerService(db).delete_customer_aadhaar(
        customer_id=customer_id,
        actor=actor,
        reason=reason,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return CustomerRead.model_validate(customer)


@router.get("/{customer_id}/memberships", response_model=List[CustomerMembershipRead])
def get_customer_memberships(
    customer_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN", "STAFF")),
    db: Session = Depends(get_db),
) -> List[CustomerMembershipRead]:
    """Retrieve all memberships belonging to a specific customer."""
    CustomerService(db).get_customer(customer_id)
    return MembershipService(db).list_memberships(customer_id=customer_id)
